#ifdef _WIN32
  #define NOMINMAX
  #include <windows.h>
  #include <windowsx.h>
#else
  #include <SDL2/SDL.h>
  #include <SDL2/SDL_ttf.h>
#endif

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <optional>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

// ============================================================================
// 1. DATA STRUCTURES & DOMAIN ENTITIES (Section 3 & Section 9)
// ============================================================================

enum class SignalState { GREEN, YELLOW, ALL_RED };
enum class EventKind   { VEHICLE, INCIDENT, HOLD };

struct Vehicle {
    int id{};
    int arrival{};
    int clearance{};
    int units{};      // 1 for CAR/EMG, 2 for BUS
    int remain{};     // Remaining units to discharge
    std::string lane; // e.g., "N_S"
    std::string type; // "CAR", "BUS", "EMG"
};

struct ApproachLane {
    std::string id;
    std::deque<Vehicle> q; // FIFO Queue
    int units{};           // Current occupancy in vehicle-units
    int blockedUntil{};    // Timestep until which lane remains blocked (0 = open)
};

struct SignalPhase {
    int id{};
    std::vector<std::string> lanes;
};

struct Event {
    EventKind kind{};
    int ts{};
    int id{};
    int duration{};
    int phase{};
    std::string lane;
    std::string type;
};

struct Config {
    int rate{2};
    int minG{5};
    int maxG{15};
    int yellow{2};
    int cap{20};
    std::vector<SignalPhase> phases;
};

struct Metrics {
    int spillbacks{};
    int phaseSwitches{};
    int preemptions{};
    int greenTicks{};
    int usefulGreenTicks{};
};

struct EmergencyRequest {
    int arrival{};
    int id{};
    std::string lane;

    bool operator<(const EmergencyRequest& other) const {
        if (arrival != other.arrival) return arrival > other.arrival;
        return id > other.id;
    }
};

struct UiColor {
    unsigned char r{}, g{}, b{};
};

struct UiLogEntry {
    int ts{};
    std::string text;
    UiColor color{};
};

// ============================================================================
// 2. PARSING HELPERS
// ============================================================================

static int parsePositiveInt(const std::string& s) {
    try {
        size_t idx = 0;
        int val = std::stoi(s, &idx);
        if (idx != s.size()) return -1;
        return val;
    } catch (...) {
        return -1;
    }
}

// ============================================================================
// 3. DISCRETE-EVENT TRAFFIC SIMULATOR & SIGNAL CONTROLLER
// ============================================================================

class TrafficSimulator {
public:
    Config cfg;
    std::unordered_map<std::string, ApproachLane> lanes;
    std::vector<std::string> laneOrder;
    std::map<std::string, int> maxQueueLen;
    std::vector<Vehicle> cleared;
    std::vector<std::string> stepEventsLog;
    std::vector<std::string> stepClearedSummary;
    std::vector<UiLogEntry> uiLogs;
    Metrics metrics;

    int now{0};
    SignalState state{SignalState::GREEN};
    int stateTimer{0};
    bool done{false};

    bool load(const std::string& path, std::string& error) {
        *this = TrafficSimulator{};
        std::ifstream in(path);
        if (!in) {
            error = "Cannot open input file: " + path;
            return false;
        }

        auto nextTokens = [&](std::vector<std::string>& out) -> bool {
            std::string line;
            while (std::getline(in, line)) {
                size_t first = line.find_first_not_of(" \t\r\n");
                if (first == std::string::npos || line[first] == '#') continue;
                std::istringstream iss(line);
                out.clear();
                std::string tok;
                while (iss >> tok) out.push_back(tok);
                if (!out.empty()) return true;
            }
            return false;
        };

        std::vector<std::string> tok;
        if (!nextTokens(tok) || tok.size() != 5) {
            error = "Line 1 must contain: DischargeRate MinGreen MaxGreen YellowTime DefaultLaneCap";
            return false;
        }
        cfg.rate   = parsePositiveInt(tok[0]);
        cfg.minG   = parsePositiveInt(tok[1]);
        cfg.maxG   = parsePositiveInt(tok[2]);
        cfg.yellow = parsePositiveInt(tok[3]);
        cfg.cap    = parsePositiveInt(tok[4]);

        if (cfg.rate < 1 || cfg.minG < 1 || cfg.maxG < cfg.minG || cfg.yellow < 1 || cfg.cap < 1) {
            error = "Invalid timing/capacity bounds in header.";
            return false;
        }

        if (!nextTokens(tok) || tok.size() != 1) {
            error = "Expected N_Phases count.";
            return false;
        }
        int nPhases = parsePositiveInt(tok[0]);
        if (nPhases < 1 || nPhases > 32) {
            error = "N_Phases must be between 1 and 32.";
            return false;
        }

        std::set<int> usedPhaseIds;
        for (int i = 0; i < nPhases; ++i) {
            if (!nextTokens(tok) || tok.size() < 3) {
                error = "Invalid phase definition line.";
                return false;
            }
            SignalPhase p;
            p.id = parsePositiveInt(tok[0]);
            int k = parsePositiveInt(tok[1]);
            if (p.id < 0 || k < 1 || (int)tok.size() != k + 2 || !usedPhaseIds.insert(p.id).second) {
                error = "Invalid or duplicate Phase ID / lane count.";
                return false;
            }
            std::set<std::string> phaseLanes;
            for (int j = 0; j < k; ++j) {
                const std::string& lid = tok[j + 2];
                if (!phaseLanes.insert(lid).second) {
                    error = "Duplicate lane in phase " + std::to_string(p.id);
                    return false;
                }
                p.lanes.push_back(lid);
                ensureLane(lid);
            }
            cfg.phases.push_back(std::move(p));
        }

        if (!nextTokens(tok) || tok.size() != 1) {
            error = "Expected event count M.";
            return false;
        }
        int mEvents = parsePositiveInt(tok[0]);
        if (mEvents < 0) {
            error = "Invalid event count M.";
            return false;
        }

        std::set<int> vehicleIds;
        for (int i = 0; i < mEvents; ++i) {
            if (!nextTokens(tok)) {
                error = "Unexpected EOF while reading events.";
                return false;
            }
            Event e;
            if (tok[0] == "V" && tok.size() == 6) {
                e.kind = EventKind::VEHICLE;
                e.ts   = parsePositiveInt(tok[1]);
                e.id   = parsePositiveInt(tok[2]);
                std::string dir  = tok[3];
                std::string move = tok[4];
                e.lane = dir + "_" + move;
                e.type = tok[5];

                if (e.ts < 1 || e.id < 1 ||
                    (dir != "N" && dir != "S" && dir != "E" && dir != "W") ||
                    (move != "S" && move != "L" && move != "R") ||
                    (e.type != "CAR" && e.type != "BUS" && e.type != "EMG")) {
                    error = "Invalid Vehicle event parameters.";
                    return false;
                }
                if (!vehicleIds.insert(e.id).second) {
                    error = "Duplicate Vehicle ID #" + std::to_string(e.id);
                    return false;
                }
                if (!isLaneConfigured(e.lane)) {
                    error = "Vehicle targets unconfigured lane: " + e.lane;
                    return false;
                }
            } else if (tok[0] == "B" && (tok.size() == 4 || tok.size() == 5)) {
                int idx = (tok.size() == 4) ? 2 : 3;
                e.kind     = EventKind::INCIDENT;
                e.ts       = parsePositiveInt(tok[1]);
                e.lane     = tok[idx];
                e.duration = parsePositiveInt(tok[idx + 1]);

                if (e.ts < 1 || e.duration < 1 || !isLaneConfigured(e.lane)) {
                    error = "Invalid Incident event or unknown lane: " + e.lane;
                    return false;
                }
            } else if (tok[0] == "H" && tok.size() == 4) {
                e.kind     = EventKind::HOLD;
                e.ts       = parsePositiveInt(tok[1]);
                e.phase    = parsePositiveInt(tok[2]);
                e.duration = parsePositiveInt(tok[3]);

                if (e.ts < 1 || e.duration < 1 || findPhaseIndex(e.phase) < 0) {
                    error = "Invalid Manual Hold event or unknown Phase ID.";
                    return false;
                }
            } else {
                error = "Malformed event line (expected V, B, or H).";
                return false;
            }
            events.push_back(std::move(e));
        }

        std::stable_sort(events.begin(), events.end(), [](const Event& a, const Event& b) {
            return a.ts < b.ts;
        });

        pushUiLog("Scenario loaded. Click START or STEP +1s.", {91, 220, 195});
        return true;
    }

    void tick() {
        if (done || cfg.phases.empty()) return;
        ++now;
        stepEventsLog.clear();
        stepClearedSummary.clear();

        for (const auto& lid : laneOrder) {
            auto& lane = lanes[lid];
            if (lane.blockedUntil > 0 && now == lane.blockedUntil + 1) {
                lane.blockedUntil = 0;
                std::string msg = "Lane " + lid + " reopened after incident.";
                stepEventsLog.push_back(msg);
                pushUiLog(msg, {91, 220, 195});
            }
        }

        processEvents();
        updateSignalState();
        dischargeVehicles();
        checkCompletion();
    }

    bool writeReport(const std::string& path, std::string& error) const {
        std::ofstream out(path);
        if (!out) {
            error = "Cannot write output file: " + path;
            return false;
        }

        std::vector<Vehicle> sorted = cleared;
        std::stable_sort(sorted.begin(), sorted.end(), [](const Vehicle& a, const Vehicle& b) {
            if (a.clearance != b.clearance) return a.clearance < b.clearance;
            return a.id < b.id;
        });

        int carCnt = 0, busCnt = 0, emgCnt = 0, totalUnits = 0;
        double totalDelay = 0.0, carDelay = 0.0, busDelay = 0.0, emgDelay = 0.0;
        std::map<char, int> approachCounts{{'N', 0}, {'S', 0}, {'E', 0}, {'W', 0}};

        out << "# CT VID LaneID Type AT WT\n";
        for (const auto& v : sorted) {
            int wt = v.clearance - v.arrival;
            out << v.clearance << ' ' << v.id << ' ' << v.lane << ' '
                << v.type << ' ' << v.arrival << ' ' << wt << '\n';

            totalUnits += v.units;
            totalDelay += wt;
            if (!v.lane.empty()) approachCounts[v.lane[0]]++;

            if (v.type == "CAR") { carCnt++; carDelay += wt; }
            else if (v.type == "BUS") { busCnt++; busDelay += wt; }
            else if (v.type == "EMG") { emgCnt++; emgDelay += wt; }
        }

        double simMinutes = now > 0 ? (now / 60.0) : 0.0;
        double throughput = simMinutes > 0.0 ? (totalUnits / simMinutes) : 0.0;
        double greenUtil  = metrics.greenTicks > 0
                                ? (100.0 * metrics.usefulGreenTicks / metrics.greenTicks)
                                : 0.0;

        out << std::fixed << std::setprecision(2);
        out << "\n========================================\n";
        out << "AGGREGATE SUMMARY STATISTICS\n";
        out << "========================================\n";
        out << "Total Simulation Timesteps: " << now << " s\n";
        out << "Total Vehicles Cleared: " << sorted.size() << "\n";
        out << "Total Vehicle-Units Cleared: " << totalUnits << "\n";
        out << "Breakdown by Vehicle Type: CAR=" << carCnt
            << ", BUS=" << busCnt << ", EMG=" << emgCnt << "\n";
        out << "Breakdown by Approach: N=" << approachCounts['N']
            << ", S=" << approachCounts['S']
            << ", E=" << approachCounts['E']
            << ", W=" << approachCounts['W'] << "\n";
        out << "Throughput (veh-units/min): " << throughput << "\n\n";

        out << "--- Delay Metrics ---\n";
        out << "Overall Average Queue Delay (WT): "
            << (sorted.empty() ? 0.0 : totalDelay / sorted.size()) << " s\n";
        out << "Average Delay (CAR): " << (carCnt ? carDelay / carCnt : 0.0) << " s\n";
        out << "Average Delay (BUS): " << (busCnt ? busDelay / busCnt : 0.0) << " s\n";
        out << "Emergency Vehicle Average Delay (EMG): " << (emgCnt ? emgDelay / emgCnt : 0.0) << " s\n\n";

        out << "--- Queue & Spillback Metrics ---\n";
        out << "Max Queue Length per Lane (vehicle-units):\n";
        for (const auto& lid : laneOrder) {
            auto it = maxQueueLen.find(lid);
            out << "  " << lid << ": " << (it != maxQueueLen.end() ? it->second : 0) << "\n";
        }
        out << "Total Spillback Events: " << metrics.spillbacks << "\n\n";

        out << "--- Signal Efficiency ---\n";
        out << "Total Phase Switches: " << metrics.phaseSwitches << "\n";
        out << "Emergency Preemptions Executed: " << metrics.preemptions << "\n";
        out << "Green-Time Utilization: " << greenUtil << "%\n";
        return true;
    }

    const SignalPhase& activePhase() const {
        static const SignalPhase empty{};
        if (cfg.phases.empty()) return empty;
        return cfg.phases[std::clamp(currentPhaseIdx, 0, (int)cfg.phases.size() - 1)];
    }

    bool isLaneBlocked(const ApproachLane& l) const {
        return l.blockedUntil > 0 && now <= l.blockedUntil;
    }

    bool isLaneGreen(const std::string& lid) const {
        if (state != SignalState::GREEN) return false;
        const auto& p = activePhase();
        return std::find(p.lanes.begin(), p.lanes.end(), lid) != p.lanes.end();
    }

    int totalQueuedUnits() const {
        int total = 0;
        for (const auto& kv : lanes) total += kv.second.units;
        return total;
    }

    std::optional<EmergencyRequest> activeEmergency() {
        while (!emergencyPQ.empty()) {
            EmergencyRequest top = emergencyPQ.top();
            auto it = lanes.find(top.lane);
            bool stillWaiting = (it != lanes.end()) &&
                std::any_of(it->second.q.begin(), it->second.q.end(), [&](const Vehicle& v) {
                    return v.id == top.id && v.type == "EMG";
                });
            if (stillWaiting) return top;
            emergencyPQ.pop();
        }
        return std::nullopt;
    }

private:
    std::vector<Event> events;
    size_t eventCursor{0};
    int currentPhaseIdx{0};
    int targetPhaseIdx{-1};
    int holdRemaining{0};
    std::optional<std::pair<int, int>> pendingHold;
    std::priority_queue<EmergencyRequest> emergencyPQ;

    void pushUiLog(const std::string& msg, UiColor col) {
        uiLogs.insert(uiLogs.begin(), UiLogEntry{now, msg, col});
        if (uiLogs.size() > 24) uiLogs.pop_back();
    }

    void ensureLane(const std::string& lid) {
        if (!lanes.count(lid)) {
            lanes[lid] = ApproachLane{lid};
            maxQueueLen[lid] = 0;
            laneOrder.push_back(lid);
        }
    }

    bool isLaneConfigured(const std::string& lid) const {
        for (const auto& p : cfg.phases) {
            if (std::find(p.lanes.begin(), p.lanes.end(), lid) != p.lanes.end()) return true;
        }
        return false;
    }

    int findPhaseIndex(int phaseId) const {
        for (size_t i = 0; i < cfg.phases.size(); ++i) {
            if (cfg.phases[i].id == phaseId) return static_cast<int>(i);
        }
        return -1;
    }

    int findPhaseForLane(const std::string& lid) const {
        for (size_t i = 0; i < cfg.phases.size(); ++i) {
            const auto& pl = cfg.phases[i].lanes;
            if (std::find(pl.begin(), pl.end(), lid) != pl.end()) return static_cast<int>(i);
        }
        return -1;
    }

    int phasePressure(const SignalPhase& p) const {
        int sum = 0;
        for (const auto& lid : p.lanes) {
            const auto& l = lanes.at(lid);
            if (isLaneBlocked(l)) continue;
            int emgCount = static_cast<int>(std::count_if(l.q.begin(), l.q.end(), [](const Vehicle& v) {
                return v.type == "EMG";
            }));
            sum += l.units + 10 * emgCount;
        }
        return sum;
    }

    int selectNextPhase(bool excludeCurrent = false) const {
        int bestIdx = currentPhaseIdx;
        int bestScore = -1;
        int n = static_cast<int>(cfg.phases.size());

        for (int offset = 1; offset <= n; ++offset) {
            int idx = (currentPhaseIdx + offset) % n;
            if (excludeCurrent && idx == currentPhaseIdx && n > 1) continue;
            int score = phasePressure(cfg.phases[idx]);
            if (score > bestScore) {
                bestScore = score;
                bestIdx = idx;
            }
        }
        return bestIdx;
    }

    void startYellowTransition(int nextIdx, bool isPreemption, const std::string& reason) {
        if (state != SignalState::GREEN) {
            targetPhaseIdx = nextIdx;
            return;
        }
        state = SignalState::YELLOW;
        stateTimer = 0;
        targetPhaseIdx = nextIdx;
        holdRemaining = 0;
        if (isPreemption) metrics.preemptions++;
        stepEventsLog.push_back(reason);
        pushUiLog(reason, isPreemption ? UiColor{255, 99, 119} : UiColor{255, 190, 73});
    }

    void enterGreenPhase(int nextIdx) {
        int chosen = (nextIdx < 0) ? selectNextPhase(false) : nextIdx;
        if (chosen != currentPhaseIdx) {
            metrics.phaseSwitches++;
        }
        currentPhaseIdx = chosen;
        state = SignalState::GREEN;
        stateTimer = 0;
        targetPhaseIdx = -1;

        if (pendingHold && pendingHold->first == activePhase().id) {
            holdRemaining = pendingHold->second;
            pendingHold.reset();
            std::string hMsg = "Manual hold active on Phase " + std::to_string(activePhase().id);
            stepEventsLog.push_back(hMsg);
            pushUiLog(hMsg, {255, 190, 73});
        }
        std::string gMsg = "GREEN: Phase " + std::to_string(activePhase().id) + " active.";
        stepEventsLog.push_back(gMsg);
        pushUiLog(gMsg, {61, 218, 195});
    }

    void processEvents() {
        while (eventCursor < events.size() && events[eventCursor].ts == now) {
            const Event& e = events[eventCursor++];

            if (e.kind == EventKind::VEHICLE) {
                auto& l = lanes[e.lane];
                int units = (e.type == "BUS") ? 2 : 1;

                if (l.units + units > cfg.cap) {
                    metrics.spillbacks++;
                    std::string sMsg = "SPILLBACK: #" + std::to_string(e.id) + " dropped on " + e.lane;
                    stepEventsLog.push_back(sMsg);
                    pushUiLog(sMsg, {255, 99, 119});
                    continue;
                }

                l.q.push_back(Vehicle{e.id, now, 0, units, units, e.lane, e.type});
                l.units += units;
                maxQueueLen[e.lane] = std::max(maxQueueLen[e.lane], l.units);

                if (e.type == "EMG") {
                    emergencyPQ.push(EmergencyRequest{now, e.id, e.lane});
                    std::string eMsg = "EMERGENCY: #" + std::to_string(e.id) + " -> " + e.lane;
                    stepEventsLog.push_back(eMsg);
                    pushUiLog(eMsg, {255, 99, 119});
                } else {
                    std::string aMsg = "ARRIVAL: #" + std::to_string(e.id) + " (" + e.type + ") -> " + e.lane;
                    stepEventsLog.push_back(aMsg);
                    pushUiLog(aMsg, {143, 169, 198});
                }
            } else if (e.kind == EventKind::INCIDENT) {
                auto& l = lanes[e.lane];
                l.blockedUntil = std::max(l.blockedUntil, now + e.duration - 1);
                std::string bMsg = "INCIDENT: " + e.lane + " blocked (" + std::to_string(e.duration) + "s)";
                stepEventsLog.push_back(bMsg);
                pushUiLog(bMsg, {255, 99, 119});
            } else if (e.kind == EventKind::HOLD) {
                int pIdx = findPhaseIndex(e.phase);
                if (pIdx < 0) continue;
                pendingHold = std::make_pair(e.phase, e.duration);
                if (pIdx == currentPhaseIdx && state == SignalState::GREEN) {
                    holdRemaining = e.duration;
                    pendingHold.reset();
                    std::string hMsg = "HOLD: Phase " + std::to_string(e.phase) + " held (" + std::to_string(e.duration) + "s)";
                    stepEventsLog.push_back(hMsg);
                    pushUiLog(hMsg, {255, 190, 73});
                } else if (state == SignalState::GREEN) {
                    startYellowTransition(pIdx, false, "MANUAL HOLD -> Phase " + std::to_string(e.phase));
                } else {
                    targetPhaseIdx = pIdx;
                }
            }
        }
    }

    void updateSignalState() {
        bool activePhaseHasEMG = false;
        if (state == SignalState::GREEN) {
            for (const auto& lid : activePhase().lanes) {
                const auto& l = lanes[lid];
                if (!isLaneBlocked(l) &&
                    std::any_of(l.q.begin(), l.q.end(), [](const Vehicle& v) { return v.type == "EMG"; })) {
                    activePhaseHasEMG = true;
                    break;
                }
            }
        }

        if (!activePhaseHasEMG) {
            if (auto emg = activeEmergency()) {
                int emgPhase = findPhaseForLane(emg->lane);
                if (emgPhase >= 0 && !isLaneBlocked(lanes[emg->lane])) {
                    if (state == SignalState::GREEN && emgPhase != currentPhaseIdx) {
                        startYellowTransition(emgPhase, true, "EMERGENCY PREEMPTION -> Phase " + std::to_string(cfg.phases[emgPhase].id));
                    } else if (state != SignalState::GREEN) {
                        targetPhaseIdx = emgPhase;
                    }
                }
            }
        }

        if (state == SignalState::GREEN) {
            ++stateTimer;

            if (holdRemaining > 0) {
                --holdRemaining;
                return;
            }
            if (pendingHold) {
                int pIdx = findPhaseIndex(pendingHold->first);
                if (pIdx >= 0 && pIdx != currentPhaseIdx) {
                    startYellowTransition(pIdx, false, "MANUAL HOLD: Safe Yellow transition.");
                    return;
                }
            }

            if (stateTimer > cfg.minG) {
                int curPressure = phasePressure(activePhase());
                int nextIdx = selectNextPhase(true);
                int otherPressure = (nextIdx != currentPhaseIdx) ? phasePressure(cfg.phases[nextIdx]) : 0;

                if ((stateTimer > cfg.maxG && otherPressure > 0) ||
                    (curPressure == 0 && otherPressure > 0)) {
                    startYellowTransition(nextIdx, false, "ACTUATED SWITCH -> Phase " + std::to_string(cfg.phases[nextIdx].id));
                }
            }
        } else if (state == SignalState::YELLOW) {
            ++stateTimer;
            if (stateTimer > cfg.yellow) {
                state = SignalState::ALL_RED;
                stateTimer = 1;
                stepEventsLog.push_back("ALL RED: 1s safety clearance.");
                pushUiLog("ALL RED: safety clearance.", {255, 190, 73});
            }
        } else if (state == SignalState::ALL_RED) {
            enterGreenPhase(targetPhaseIdx);
            stateTimer = 1;
        }
    }

    void dischargeVehicles() {
        if (state != SignalState::GREEN) return;

        metrics.greenTicks++;
        bool anyDischarged = false;

        for (const auto& lid : activePhase().lanes) {
            auto& l = lanes[lid];
            if (isLaneBlocked(l) || l.q.empty()) continue;

            int capacityLeft = cfg.rate;
            while (capacityLeft > 0 && !l.q.empty()) {
                Vehicle& front = l.q.front();
                int stepUnits = std::min(capacityLeft, front.remain);
                front.remain -= stepUnits;
                capacityLeft -= stepUnits;
                anyDischarged = true;

                if (front.remain == 0) {
                    Vehicle exited = front;
                    l.q.pop_front();
                    l.units -= exited.units;
                    exited.clearance = now;
                    cleared.push_back(exited);

                    if (exited.type == "EMG") {
                        activeEmergency();
                    }

                    int wt = exited.clearance - exited.arrival;
                    stepClearedSummary.push_back(
                        "VID=" + std::to_string(exited.id) + " [" + exited.type + "] on " +
                        exited.lane + " (AT=" + std::to_string(exited.arrival) +
                        ", CT=" + std::to_string(exited.clearance) +
                        ", WT=" + std::to_string(wt) + "s)");
                    pushUiLog("CLEARED: #" + std::to_string(exited.id) + " (" + exited.lane + ") WT=" + std::to_string(wt) + "s",
                              exited.type == "EMG" ? UiColor{255, 99, 119} : UiColor{61, 218, 195});
                } else {
                    std::string pMsg = "Partial discharge: #" + std::to_string(front.id) +
                                       " (" + std::to_string(front.remain) + "u left)";
                    stepEventsLog.push_back(pMsg);
                    pushUiLog(pMsg, {80, 160, 255});
                    break;
                }
            }
        }

        if (anyDischarged) {
            metrics.usefulGreenTicks++;
        }
    }

    void checkCompletion() {
        bool anyQueued = false;
        bool anyBlocked = false;
        for (const auto& kv : lanes) {
            if (!kv.second.q.empty()) anyQueued = true;
            if (isLaneBlocked(kv.second)) anyBlocked = true;
        }
        if (eventCursor == events.size() && !anyQueued && !anyBlocked &&
            state == SignalState::GREEN && holdRemaining == 0 && !pendingHold && now > 0) {
            done = true;
            pushUiLog("SIMULATION COMPLETE!", {61, 218, 195});
        }
    }
};

// ============================================================================
// 4. CONSOLE INTERACTIVE & SILENT MODES (Section 7.1 & Section 7.2)
// ============================================================================

static void printInteractiveSnapshot(TrafficSimulator& sim) {
    std::string st = (sim.state == SignalState::GREEN)  ? "GREEN"
                   : (sim.state == SignalState::YELLOW) ? "YELLOW"
                                                        : "ALL_RED";

    std::cout << "\n====================================================================\n";
    std::cout << "[TS = " << sim.now << "]  ACTIVE PHASE: " << sim.activePhase().id
              << "  |  STATE: " << st << " (Timer: " << sim.stateTimer << "s)\n";
    std::cout << "--------------------------------------------------------------------\n";

    if (auto emg = sim.activeEmergency()) {
        std::cout << ">>> [EMERGENCY ALERT] Vehicle #" << emg->id
                  << " waiting on lane " << emg->lane << " (AT=" << emg->arrival << ") <<<\n";
    } else {
        std::cout << "Emergency Status: Normal (No pending emergency preemption)\n";
    }

    if (!sim.stepEventsLog.empty()) {
        std::cout << "\nEvents & Transitions:\n";
        for (const auto& msg : sim.stepEventsLog) std::cout << "  -> " << msg << "\n";
    }

    std::cout << "\nApproach Lanes:\n";
    for (const auto& lid : sim.laneOrder) {
        const auto& l = sim.lanes[lid];
        std::string status = sim.isLaneBlocked(l) ? "BLOCKED"
                           : sim.isLaneGreen(lid) ? "OPEN (GREEN)"
                                                  : "OPEN (RED)";
        std::string frontStr = l.q.empty()
                                   ? "None"
                                   : ("#" + std::to_string(l.q.front().id) + " [" + l.q.front().type + "]");
        std::cout << "  - " << std::left << std::setw(6) << lid
                  << " | Status: " << std::setw(13) << status
                  << " | Vehicles: " << std::setw(2) << l.q.size()
                  << " (" << l.units << "/" << sim.cfg.cap << " units)"
                  << " | Front: " << frontStr << "\n";
    }

    std::cout << "\nCleared Vehicles This Timestep:\n";
    if (sim.stepClearedSummary.empty()) std::cout << "  (None)\n";
    else for (const auto& line : sim.stepClearedSummary) std::cout << "  * " << line << "\n";
    std::cout << "====================================================================\n";
}

static int runConsoleMode(const std::string& inputPath, const std::string& outputPath, bool interactive) {
    TrafficSimulator sim;
    std::string err;
    if (!sim.load(inputPath, err)) {
        std::cerr << "Error: " << err << "\n";
        return 1;
    }

    if (interactive) {
        std::cout << "\n--- INTERACTIVE MODE (Section 7.1) ---\n";
        std::cout << "Press [ENTER] to advance 1 second, or type 'q' + [ENTER] to finish.\n";
    }

    bool fastForward = false;
    while (!sim.done) {
        sim.tick();
        if (interactive && !fastForward) {
            printInteractiveSnapshot(sim);
            if (!sim.done) {
                std::cout << "Press [ENTER] for next timestep (or 'q' to finish): ";
                std::string cmd;
                std::getline(std::cin, cmd);
                if (!cmd.empty() && (cmd[0] == 'q' || cmd[0] == 'Q')) fastForward = true;
            }
        }
    }

    if (!sim.writeReport(outputPath, err)) {
        std::cerr << "Error writing output: " << err << "\n";
        return 1;
    }

    if (interactive) {
        std::cout << "\nSimulation completed at TS = " << sim.now << "s.\n";
        std::cout << "Output saved to: " << outputPath << "\n";
    }
    return 0;
}

// ============================================================================
// 5A. WINDOWS NATIVE WIN32 GUI (When compiled on Windows)
// ============================================================================
#ifdef _WIN32

constexpr COLORREF W_BG     = RGB(5, 17, 31);
constexpr COLORREF W_PANEL  = RGB(12, 31, 53);
constexpr COLORREF W_PANEL2 = RGB(15, 39, 65);
constexpr COLORREF W_LINE   = RGB(37, 65, 91);
constexpr COLORREF W_TEXT   = RGB(233, 243, 255);
constexpr COLORREF W_MUTED  = RGB(143, 169, 198);
constexpr COLORREF W_AQUA   = RGB(61, 218, 195);
constexpr COLORREF W_BLUE   = RGB(80, 160, 255);
constexpr COLORREF W_YELLOW = RGB(255, 190, 73);
constexpr COLORREF W_RED    = RGB(255, 99, 119);

static TrafficSimulator gSim;
static bool gRunning = false;
static int gSpeedMult = 1;
static std::string gInputPath  = "smart_traffic_input.txt";
static std::string gOutputPath = "smart_traffic_output.txt";
struct WinBtn { RECT r; int id; std::wstring title; COLORREF color; };
static std::vector<WinBtn> gButtons;

static std::wstring toW(const std::string& s) {
    if (s.empty()) return L"";
    int len = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, nullptr, 0);
    std::wstring w(len > 0 ? len - 1 : 0, L'\0');
    if (len > 0) MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, &w[0], len);
    return w;
}

static void wBox(HDC d, RECT r, COLORREF c, int rad = 12) {
    HBRUSH b = CreateSolidBrush(c);
    HPEN p = CreatePen(PS_SOLID, 1, c);
    auto a = SelectObject(d, b), q = SelectObject(d, p);
    RoundRect(d, r.left, r.top, r.right, r.bottom, rad, rad);
    SelectObject(d, a); SelectObject(d, q);
    DeleteObject(b); DeleteObject(p);
}

static void wStroke(HDC d, RECT r, COLORREF fill, COLORREF border, int rad = 12) {
    HBRUSH b = CreateSolidBrush(fill);
    HPEN p = CreatePen(PS_SOLID, 1, border);
    auto a = SelectObject(d, b), q = SelectObject(d, p);
    RoundRect(d, r.left, r.top, r.right, r.bottom, rad, rad);
    SelectObject(d, a); SelectObject(d, q);
    DeleteObject(b); DeleteObject(p);
}

static void wLabel(HDC d, const std::wstring& s, RECT r, int sz, int weight, COLORREF c,
                   UINT f = DT_LEFT | DT_VCENTER | DT_SINGLELINE) {
    HFONT h = CreateFontW(-sz, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                          CLEARTYPE_QUALITY, 0, L"Segoe UI");
    auto old = SelectObject(d, h);
    SetBkMode(d, TRANSPARENT);
    SetTextColor(d, c);
    DrawTextW(d, s.c_str(), -1, &r, f);
    SelectObject(d, old);
    DeleteObject(h);
}

static void wCard(HDC d, RECT r, const std::wstring& a, const std::wstring& b,
                  const std::wstring& c, COLORREF ac) {
    wStroke(d, r, W_PANEL2, W_LINE);
    wLabel(d, a, {r.left + 14, r.top + 8, r.right - 8, r.top + 25}, 11, 600, W_MUTED);
    wLabel(d, b, {r.left + 14, r.top + 27, r.right - 8, r.top + 56}, 21, 700, W_TEXT);
    wLabel(d, c, {r.left + 14, r.bottom - 23, r.right - 8, r.bottom - 6}, 11, 400, ac);
}

static void wDrawMap(HDC d, RECT r) {
    wBox(d, r, RGB(8, 27, 47));
    int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
    RECT v{cx - 95, r.top, cx + 95, r.bottom}, h{r.left, cy - 64, r.right, cy + 64};
    HBRUSH road = CreateSolidBrush(RGB(24, 48, 67));
    FillRect(d, &v, road); FillRect(d, &h, road);
    DeleteObject(road);

    RECT core{cx - 65, cy - 48, cx + 65, cy + 48};
    wStroke(d, core, RGB(11, 37, 57), RGB(63, 98, 121));
    wLabel(d, L"SMART", {core.left, core.top + 20, core.right, core.top + 42}, 11, 700, RGB(110, 151, 175), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    wLabel(d, L"JUNCTION", {core.left, core.top + 42, core.right, core.top + 64}, 10, 700, RGB(110, 151, 175), DT_CENTER | DT_VCENTER | DT_SINGLELINE);

    std::map<char, POINT> bulbs{{'N', {cx - 50, cy - 72}}, {'S', {cx + 50, cy + 72}}, {'E', {cx + 80, cy - 36}}, {'W', {cx - 80, cy + 36}}};
    std::map<char, POINT> starts{{'N', {cx - 34, cy - 92}}, {'S', {cx + 22, cy + 78}}, {'E', {cx + 88, cy - 30}}, {'W', {cx - 106, cy + 16}}};

    COLORREF stCol = (gSim.state == SignalState::GREEN) ? W_AQUA : (gSim.state == SignalState::YELLOW) ? W_YELLOW : W_RED;

    for (char dir : {'N', 'S', 'E', 'W'}) {
        bool open = false, blk = false;
        std::vector<Vehicle> cars;
        for (const auto& lid : gSim.laneOrder) {
            if (!lid.empty() && lid[0] == dir) {
                const auto& l = gSim.lanes[lid];
                open |= gSim.isLaneGreen(lid);
                blk  |= gSim.isLaneBlocked(l);
                for (const auto& z : l.q) if (cars.size() < 6) cars.push_back(z);
            }
        }
        auto p = bulbs[dir];
        wBox(d, {p.x - 6, p.y - 6, p.x + 6, p.y + 6}, blk ? W_RED : (open ? stCol : W_RED), 6);
        for (size_t i = 0; i < cars.size(); i++) {
            const auto& z = cars[i];
            COLORREF c = (z.type == "EMG") ? W_RED : (z.type == "BUS") ? W_YELLOW : W_BLUE;
            int o = (int)i * 18;
            auto s = starts[dir];
            RECT q{};
            if (dir == 'N') q = {s.x, s.y - o - (z.type == "BUS" ? 18 : 12), s.x + 14, s.y - o};
            if (dir == 'S') q = {s.x, s.y + o, s.x + 14, s.y + o + (z.type == "BUS" ? 18 : 12)};
            if (dir == 'E') q = {s.x + o, s.y, s.x + o + (z.type == "BUS" ? 18 : 12), s.y + 14};
            if (dir == 'W') q = {s.x - o - (z.type == "BUS" ? 18 : 12), s.y, s.x - o, s.y + 14};
            wBox(d, q, c, 3);
        }
    }
    wLabel(d, L"N", {cx - 10, r.top + 6, cx + 10, r.top + 22}, 11, 700, W_MUTED, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    wLabel(d, L"S", {cx - 10, r.bottom - 22, cx + 10, r.bottom - 6}, 11, 700, W_MUTED, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    wLabel(d, L"W", {r.left + 8, cy - 8, r.left + 24, cy + 8}, 11, 700, W_MUTED);
    wLabel(d, L"E", {r.right - 24, cy - 8, r.right - 8, cy + 8}, 11, 700, W_MUTED);
}

static void wLaneCard(HDC d, RECT r, const ApproachLane& l) {
    bool b = gSim.isLaneBlocked(l), g = gSim.isLaneGreen(l.id);
    wStroke(d, r, b ? RGB(64, 29, 45) : g ? RGB(18, 69, 70) : RGB(8, 27, 47),
            b ? RGB(148, 57, 75) : g ? RGB(46, 147, 139) : W_LINE, 9);
    wLabel(d, toW(l.id), {r.left + 9, r.top + 5, r.left + 65, r.top + 24}, 13, 700, W_TEXT);
    wLabel(d, b ? L"BLOCKED" : g ? L"OPEN · GREEN" : L"OPEN · RED",
           {r.left + 68, r.top + 5, r.right - 9, r.top + 24}, 10, 600,
           b ? RGB(255, 163, 174) : g ? RGB(124, 238, 220) : W_MUTED, DT_RIGHT | DT_VCENTER | DT_SINGLELINE);

    RECT bar{r.left + 9, r.top + 31, r.right - 9, r.top + 36};
    HBRUSH h = CreateSolidBrush(RGB(25, 52, 74));
    FillRect(d, &bar, h);
    DeleteObject(h);
    bar.right = bar.left + (bar.right - bar.left) * std::min(l.units, gSim.cfg.cap) / std::max(1, gSim.cfg.cap);
    h = CreateSolidBrush(b ? W_RED : W_AQUA);
    FillRect(d, &bar, h);
    DeleteObject(h);

    std::wstring front = l.q.empty() ? L"Empty" : (L"Front: #" + std::to_wstring(l.q.front().id) + L" [" + toW(l.q.front().type) + L"]");
    wLabel(d, std::to_wstring(l.units) + L"/" + std::to_wstring(gSim.cfg.cap) + L"u | " + front,
           {r.left + 9, r.bottom - 21, r.right - 9, r.bottom - 5}, 10, 400, W_MUTED);
}

static void wPaint(HWND w, HDC screenDC) {
    RECT c; GetClientRect(w, &c);
    int Wd = c.right, H = c.bottom;
    if (Wd <= 0 || H <= 0) return;

    HDC d = CreateCompatibleDC(screenDC);
    HBITMAP bmp = CreateCompatibleBitmap(screenDC, Wd, H);
    HGDIOBJ oldBmp = SelectObject(d, bmp);

    HBRUSH bg = CreateSolidBrush(W_BG);
    FillRect(d, &c, bg);
    DeleteObject(bg);
    gButtons.clear();

    HBRUSH top = CreateSolidBrush(RGB(6, 22, 39));
    RECT tr{0, 0, Wd, 72};
    FillRect(d, &tr, top);
    DeleteObject(top);

    wBox(d, {24, 16, 60, 52}, W_AQUA, 10);
    wLabel(d, L"|||", {24, 16, 60, 52}, 16, 700, RGB(4, 39, 47), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    wLabel(d, L"SMART TRAFFIC CONTROL", {74, 14, 420, 32}, 11, 700, W_AQUA);
    wLabel(d, L"Intersection & Corridor Controller", {74, 31, 480, 57}, 20, 700, W_TEXT);

    wBox(d, {Wd - 215, 20, Wd - 28, 50}, gRunning ? RGB(18, 88, 76) : RGB(20, 52, 83), 15);
    wLabel(d, gRunning ? L"● LIVE SIMULATION" : gSim.done ? L"SIMULATION COMPLETE" : L"READY / PAUSED",
           {Wd - 205, 20, Wd - 38, 50}, 11, 700, gRunning ? RGB(151, 255, 237) : RGB(183, 213, 249),
           DT_CENTER | DT_VCENTER | DT_SINGLELINE);

    int sx = 22, sw = 295, mx = sx + sw + 16, mw = Wd - mx - 22;
    wStroke(d, {sx, 88, sx + sw, H - 20}, W_PANEL, W_LINE, 15);
    wLabel(d, L"SCENARIO CONTROL", {sx + 16, 104, sx + sw - 16, 122}, 11, 700, W_AQUA);
    wLabel(d, L"Native C++ Traffic Simulator", {sx + 16, 124, sx + sw - 16, 148}, 17, 700, W_TEXT);
    wLabel(d, L"Input: " + toW(gInputPath), {sx + 16, 154, sx + sw - 16, 174}, 11, 400, W_MUTED);
    wLabel(d, L"Rate: " + std::to_wstring(gSim.cfg.rate) + L" u/s  |  Cap: " + std::to_wstring(gSim.cfg.cap) + L" u", {sx + 16, 182, sx + sw - 16, 200}, 11, 400, W_MUTED);
    wLabel(d, L"Min/Max Green: " + std::to_wstring(gSim.cfg.minG) + L"s / " + std::to_wstring(gSim.cfg.maxG) + L"s", {sx + 16, 202, sx + sw - 16, 220}, 11, 400, W_MUTED);
    wLabel(d, L"Yellow Clearance: " + std::to_wstring(gSim.cfg.yellow) + L"s", {sx + 16, 222, sx + sw - 16, 240}, 11, 400, W_MUTED);
    wLabel(d, L"• FIFO lane queues\n• Emergency priority preemption\n• Actuated phase pressure\n• Safe GREEN → YELLOW → ALL RED",
           {sx + 16, 265, sx + sw - 16, 360}, 12, 400, RGB(174, 196, 219), DT_LEFT | DT_TOP | DT_WORDBREAK);

    int by = H - 205;
    gButtons = {
        {{sx + 16, by,       sx + sw - 16, by + 40}, 1, gRunning ? L"PAUSE" : L"START SIMULATION", W_AQUA},
        {{sx + 16, by + 48,  sx + sw / 2 - 4, by + 84}, 2, L"STEP +1s", RGB(24, 78, 123)},
        {{sx + sw / 2 + 4, by + 48, sx + sw - 16, by + 84}, 3, L"RESET", RGB(27, 51, 76)},
        {{sx + 16, by + 92,  sx + sw - 16, by + 128}, 4, L"SPEED: " + std::to_wstring(gSpeedMult) + L"x", RGB(24, 62, 95)},
        {{sx + 16, by + 136, sx + sw - 16, by + 174}, 5, L"EXPORT RESULTS (.txt)", RGB(28, 86, 75)}
    };
    for (const auto& b : gButtons) {
        wBox(d, b.r, b.color, 8);
        wLabel(d, b.title, b.r, 12, 700, b.id == 1 ? RGB(3, 31, 30) : W_TEXT, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    }

    int cw = (mw - 30) / 4;
    auto e = gSim.activeEmergency();
    std::wstring stStr = (gSim.state == SignalState::GREEN) ? L"GREEN" : (gSim.state == SignalState::YELLOW) ? L"YELLOW" : L"ALL RED";
    COLORREF stCol = (gSim.state == SignalState::GREEN) ? W_AQUA : (gSim.state == SignalState::YELLOW) ? W_YELLOW : W_RED;
    std::wstring pLanes = gSim.activePhase().lanes.empty() ? L"No phase" : toW(gSim.activePhase().lanes[0]);
    for (size_t i = 1; i < gSim.activePhase().lanes.size(); ++i) pLanes += L" · " + toW(gSim.activePhase().lanes[i]);

    wCard(d, {mx, 88, mx + cw, 170}, L"SIMULATION TIME", std::to_wstring(gSim.now) + L" SEC", L"Cleared: " + std::to_wstring(gSim.cleared.size()) + L" veh", W_AQUA);
    wCard(d, {mx + cw + 10, 88, mx + cw * 2 + 10, 170}, L"ACTIVE PHASE", L"PHASE " + std::to_wstring(gSim.activePhase().id), pLanes, W_BLUE);
    wCard(d, {mx + (cw + 10) * 2, 88, mx + cw * 3 + 20, 170}, L"SIGNAL STATE", stStr, L"Timer: " + std::to_wstring(gSim.stateTimer) + L" sec", stCol);
    wCard(d, {mx + (cw + 10) * 3, 88, mx + mw, 170}, L"EMERGENCY PRIORITY", e ? L"EMG #" + std::to_wstring(e->id) : L"CLEAR",
          e ? L"Waiting on " + toW(e->lane) : L"System armed", e ? W_RED : W_MUTED);

    RECT mapR{mx, 184, mx + mw, 482};
    wStroke(d, mapR, W_PANEL, W_LINE, 14);
    wLabel(d, L"LIVE INTERSECTION", {mx + 16, 196, mx + 250, 214}, 11, 700, W_AQUA);
    wDrawMap(d, {mx + 16, 222, mx + mw - 16, 466});

    int ly = 496, lw = mw * 55 / 100, rx = mx + lw + 14, rw = mw - lw - 14, bh = H - ly - 20;
    wStroke(d, {mx, ly, mx + lw, ly + bh}, W_PANEL, W_LINE, 14);
    wLabel(d, L"FIFO LANE QUEUES", {mx + 15, ly + 12, mx + 230, ly + 30}, 11, 700, W_AQUA);
    wLabel(d, L"Queued: " + std::to_wstring(gSim.totalQueuedUnits()) + L" units", {mx + 15, ly + 30, mx + 280, ly + 50}, 14, 700, W_TEXT);

    int lw2 = (lw - 42) / 2;
    for (size_t i = 0; i < gSim.laneOrder.size(); ++i) {
        int col = (int)(i % 2), row = (int)(i / 2);
        int topY = ly + 60 + row * 66;
        if (topY + 58 > ly + bh - 6) break;
        wLaneCard(d, {mx + 15 + col * (lw2 + 10), topY, mx + 15 + col * (lw2 + 10) + lw2, topY + 58}, gSim.lanes[gSim.laneOrder[i]]);
    }

    wStroke(d, {rx, ly, rx + rw, ly + bh}, W_PANEL, W_LINE, 14);
    wLabel(d, L"EVENT STREAM", {rx + 15, ly + 12, rx + 200, ly + 30}, 11, 700, W_AQUA);
    wLabel(d, L"Controller execution log", {rx + 15, ly + 30, rx + 260, ly + 50}, 14, 700, W_TEXT);

    int yy = ly + 60;
    for (const auto& z : gSim.uiLogs) {
        if (yy + 19 > ly + bh - 6) break;
        wBox(d, {rx + 15, yy, rx + 45, yy + 18}, RGB(20, 59, 83), 5);
        wLabel(d, std::to_wstring(z.ts), {rx + 15, yy, rx + 45, yy + 18}, 10, 700, W_TEXT, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        wLabel(d, toW(z.text), {rx + 52, yy - 1, rx + rw - 10, yy + 20}, 10, 400, RGB(z.color.r, z.color.g, z.color.b));
        yy += 23;
    }

    BitBlt(screenDC, 0, 0, Wd, H, d, 0, 0, SRCCOPY);
    SelectObject(d, oldBmp);
    DeleteObject(bmp);
    DeleteDC(d);
}

static void wReload(HWND w) {
    gRunning = false;
    KillTimer(w, 1);
    std::string err;
    if (!gSim.load(gInputPath, err)) {
        MessageBoxW(w, toW(err).c_str(), L"Smart Traffic - Input Error", MB_OK | MB_ICONERROR);
    }
    InvalidateRect(w, nullptr, FALSE);
}

static void wAction(HWND w, int id) {
    if (id == 1) {
        if (gSim.done) wReload(w);
        gRunning = !gRunning;
        if (gRunning) SetTimer(w, 1, 700 / gSpeedMult, nullptr);
        else KillTimer(w, 1);
    } else if (id == 2) {
        gRunning = false;
        KillTimer(w, 1);
        if (gSim.done) wReload(w);
        gSim.tick();
    } else if (id == 3) {
        wReload(w);
    } else if (id == 4) {
        gSpeedMult = (gSpeedMult == 1) ? 2 : (gSpeedMult == 2) ? 4 : 1;
        if (gRunning) SetTimer(w, 1, 700 / gSpeedMult, nullptr);
    } else if (id == 5) {
        std::string err;
        if (!gSim.writeReport(gOutputPath, err)) {
            MessageBoxW(w, toW(err).c_str(), L"Export Error", MB_OK | MB_ICONERROR);
        } else {
            MessageBoxW(w, L"Results exported to smart_traffic_output.txt.", L"Export Complete", MB_OK | MB_ICONINFORMATION);
        }
    }
    if (gSim.done) {
        gRunning = false;
        KillTimer(w, 1);
        std::string err;
        gSim.writeReport(gOutputPath, err);
    }
    InvalidateRect(w, nullptr, FALSE);
}

static LRESULT CALLBACK wProc(HWND w, UINT m, WPARAM p, LPARAM l) {
    if (m == WM_ERASEBKGND) return 1;
    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC d = BeginPaint(w, &ps);
        wPaint(w, d);
        EndPaint(w, &ps);
        return 0;
    }
    if (m == WM_TIMER && p == 1 && gRunning) {
        gSim.tick();
        if (gSim.done) {
            gRunning = false;
            KillTimer(w, 1);
            std::string err;
            gSim.writeReport(gOutputPath, err);
        }
        InvalidateRect(w, nullptr, FALSE);
        return 0;
    }
    if (m == WM_LBUTTONDOWN) {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        for (const auto& b : gButtons) {
            if (x >= b.r.left && x <= b.r.right && y >= b.r.top && y <= b.r.bottom) {
                wAction(w, b.id);
                return 0;
            }
        }
    }
    if (m == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(w, m, p, l);
}

static int runGuiMode(const std::string& inputPath, const std::string& outputPath) {
    gInputPath = inputPath;
    gOutputPath = outputPath;
    std::string err;
    if (!gSim.load(gInputPath, err)) {
        MessageBoxW(nullptr, toW(err).c_str(), L"Smart Traffic - Input Error", MB_OK | MB_ICONERROR);
    }
    HINSTANCE h = GetModuleHandleW(nullptr);
    WNDCLASSW wc{};
    wc.hInstance = h;
    wc.lpfnWndProc = wProc;
    wc.lpszClassName = L"SmartTrafficCrossPlatformWin32";
    wc.hCursor = LoadCursor(nullptr, IDC_HAND);
    RegisterClassW(&wc);

    HWND w = CreateWindowExW(0, wc.lpszClassName, L"Smart Traffic Intersection & Corridor Controller",
                             WS_OVERLAPPEDWINDOW | WS_VISIBLE, 70, 40, 1400, 880,
                             nullptr, nullptr, h, nullptr);
    ShowWindow(w, SW_SHOW);
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    return 0;
}

#else
// ============================================================================
// 5B. LINUX / POSIX SDL2 GUI (When compiled on Linux)
// ============================================================================

struct Button {
    SDL_Rect rect;
    int id;
    std::string label;
    SDL_Color bg;
    SDL_Color fg;
};

static std::string findLinuxFont() {
    const std::vector<std::string> candidates = {
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf"
    };
    for (const auto& path : candidates) {
        std::ifstream f(path);
        if (f.good()) return path;
    }
    return "";
}

static void fillRect(SDL_Renderer* r, SDL_Rect rect, SDL_Color c) {
    SDL_SetRenderDrawColor(r, c.r, c.g, c.b, c.a);
    SDL_RenderFillRect(r, &rect);
}

static void drawRectBorder(SDL_Renderer* r, SDL_Rect rect, SDL_Color fill, SDL_Color border) {
    fillRect(r, rect, fill);
    SDL_SetRenderDrawColor(r, border.r, border.g, border.b, border.a);
    SDL_RenderDrawRect(r, &rect);
}

static void drawCircle(SDL_Renderer* r, int cx, int cy, int radius, SDL_Color c) {
    SDL_SetRenderDrawColor(r, c.r, c.g, c.b, c.a);
    for (int dy = -radius; dy <= radius; ++dy) {
        int dx = static_cast<int>(std::sqrt(radius * radius - dy * dy));
        SDL_RenderDrawLine(r, cx - dx, cy + dy, cx + dx, cy + dy);
    }
}

static void drawText(SDL_Renderer* r, TTF_Font* font, const std::string& text,
                     int x, int y, SDL_Color c, int align = 0, int maxW = 0) {
    if (!font || text.empty()) return;
    SDL_Surface* surf = TTF_RenderUTF8_Blended(font, text.c_str(), c);
    if (!surf) return;
    SDL_Texture* tex = SDL_CreateTextureFromSurface(r, surf);
    if (tex) {
        SDL_Rect dst{x, y, surf->w, surf->h};
        if (align == 1 && maxW > 0) dst.x = x + (maxW - surf->w) / 2;
        else if (align == 2 && maxW > 0) dst.x = x + maxW - surf->w;
        SDL_RenderCopy(r, tex, nullptr, &dst);
        SDL_DestroyTexture(tex);
    }
    SDL_FreeSurface(surf);
}

static int runGuiMode(const std::string& inputPath, const std::string& outputPath) {
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::cerr << "SDL_Init Error: " << SDL_GetError() << "\n";
        return 1;
    }
    if (TTF_Init() != 0) {
        std::cerr << "TTF_Init Error: " << TTF_GetError() << "\n";
        SDL_Quit();
        return 1;
    }

    std::string fontPath = findLinuxFont();
    TTF_Font* fontSm = fontPath.empty() ? nullptr : TTF_OpenFont(fontPath.c_str(), 13);
    TTF_Font* fontMd = fontPath.empty() ? nullptr : TTF_OpenFont(fontPath.c_str(), 16);
    TTF_Font* fontLg = fontPath.empty() ? nullptr : TTF_OpenFont(fontPath.c_str(), 22);

    SDL_Window* win = SDL_CreateWindow(
        "Smart Traffic Intersection & Corridor Controller (Linux SDL2)",
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        1360, 840, SDL_WINDOW_SHOWN | SDL_WINDOW_RESIZABLE);

    SDL_Renderer* ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);

    TrafficSimulator sim;
    std::string statusBanner = "";
    std::string loadErr;
    if (!sim.load(inputPath, loadErr)) {
        statusBanner = "ERROR: " + loadErr;
    }

    bool runningSim = false;
    int speedMult = 1;
    Uint32 lastTickMs = SDL_GetTicks();
    bool quit = false;

    const SDL_Color COL_BG     {5, 17, 31, 255};
    const SDL_Color COL_TOP    {7, 24, 42, 255};
    const SDL_Color COL_PANEL  {12, 31, 53, 255};
    const SDL_Color COL_CARD   {15, 39, 65, 255};
    const SDL_Color COL_BORDER {37, 65, 91, 255};
    const SDL_Color COL_TEXT   {233, 243, 255, 255};
    const SDL_Color COL_MUTED  {143, 169, 198, 255};
    const SDL_Color COL_AQUA   {61, 218, 195, 255};
    const SDL_Color COL_BLUE   {80, 160, 255, 255};
    const SDL_Color COL_YELLOW {255, 190, 73, 255};
    const SDL_Color COL_RED    {255, 99, 119, 255};

    while (!quit) {
        int W = 1360, H = 840;
        SDL_GetWindowSize(win, &W, &H);

        int sx = 20, sw = 290;
        int by = H - 220;
        std::vector<Button> buttons = {
            {{sx + 16, by,       sw - 32, 42}, 1, runningSim ? "PAUSE" : "START SIMULATION", COL_AQUA, {5, 25, 28, 255}},
            {{sx + 16, by + 50,  (sw - 40) / 2, 38}, 2, "STEP +1s", {24, 78, 123, 255}, COL_TEXT},
            {{sx + 24 + (sw - 40) / 2, by + 50, (sw - 40) / 2, 38}, 3, "RESET", {30, 55, 82, 255}, COL_TEXT},
            {{sx + 16, by + 96,  sw - 32, 38}, 4, "SPEED: " + std::to_string(speedMult) + "x", {24, 62, 95, 255}, COL_YELLOW},
            {{sx + 16, by + 142, sw - 32, 40}, 5, "EXPORT REPORT (.txt)", {28, 86, 75, 255}, COL_TEXT}
        };

        SDL_Event ev;
        while (SDL_PollEvent(&ev)) {
            if (ev.type == SDL_QUIT) {
                quit = true;
            } else if (ev.type == SDL_KEYDOWN) {
                if (ev.key.keysym.sym == SDLK_SPACE) {
                    if (sim.done) sim.load(inputPath, loadErr);
                    runningSim = !runningSim;
                    lastTickMs = SDL_GetTicks();
                } else if (ev.key.keysym.sym == SDLK_RIGHT) {
                    if (sim.done) sim.load(inputPath, loadErr);
                    sim.tick();
                } else if (ev.key.keysym.sym == SDLK_r) {
                    runningSim = false;
                    sim.load(inputPath, loadErr);
                    statusBanner = "Scenario reset.";
                }
            } else if (ev.type == SDL_MOUSEBUTTONDOWN && ev.button.button == SDL_BUTTON_LEFT) {
                int mx = ev.button.x, my = ev.button.y;
                for (const auto& b : buttons) {
                    if (mx >= b.rect.x && mx <= b.rect.x + b.rect.w &&
                        my >= b.rect.y && my <= b.rect.y + b.rect.h) {
                        if (b.id == 1) {
                            if (sim.done) sim.load(inputPath, loadErr);
                            runningSim = !runningSim;
                            lastTickMs = SDL_GetTicks();
                        } else if (b.id == 2) {
                            runningSim = false;
                            if (sim.done) sim.load(inputPath, loadErr);
                            sim.tick();
                        } else if (b.id == 3) {
                            runningSim = false;
                            sim.load(inputPath, loadErr);
                            statusBanner = "Simulation reset.";
                        } else if (b.id == 4) {
                            speedMult = (speedMult == 1) ? 2 : (speedMult == 2) ? 4 : 1;
                        } else if (b.id == 5) {
                            std::string wErr;
                            if (sim.writeReport(outputPath, wErr)) {
                                statusBanner = "Saved to " + outputPath;
                            } else {
                                statusBanner = "Error: " + wErr;
                            }
                        }
                    }
                }
            }
        }

        Uint32 intervalMs = static_cast<Uint32>(750 / speedMult);
        if (runningSim && !sim.done && SDL_GetTicks() - lastTickMs >= intervalMs) {
            sim.tick();
            lastTickMs = SDL_GetTicks();
            if (sim.done) {
                runningSim = false;
                std::string wErr;
                if (sim.writeReport(outputPath, wErr)) {
                    statusBanner = "Completed & exported to " + outputPath;
                }
            }
        }

        fillRect(ren, {0, 0, W, H}, COL_BG);
        fillRect(ren, {0, 0, W, 68}, COL_TOP);
        fillRect(ren, {20, 14, 40, 40}, COL_AQUA);
        drawText(ren, fontLg, "|||", 20, 20, {5, 30, 35, 255}, 1, 40);
        drawText(ren, fontSm, "SMART TRAFFIC CONTROL SYSTEM", 72, 14, COL_AQUA);
        drawText(ren, fontLg, "Intersection & Corridor Simulator", 72, 32, COL_TEXT);

        SDL_Color badgeCol = runningSim ? SDL_Color{18, 92, 78, 255}
                           : sim.done   ? SDL_Color{24, 78, 123, 255}
                                        : SDL_Color{22, 48, 76, 255};
        std::string badgeTxt = runningSim ? "LIVE SIMULATION"
                             : sim.done   ? "COMPLETED"
                                          : "READY / PAUSED";
        drawRectBorder(ren, {W - 210, 18, 190, 32}, badgeCol, COL_BORDER);
        drawText(ren, fontSm, badgeTxt, W - 210, 26, COL_TEXT, 1, 190);

        drawRectBorder(ren, {sx, 84, sw, H - 104}, COL_PANEL, COL_BORDER);
        drawText(ren, fontSm, "SCENARIO CONTROL", sx + 16, 100, COL_AQUA);
        drawText(ren, fontMd, "Linux SDL2 Visual Mode", sx + 16, 122, COL_TEXT);
        drawText(ren, fontSm, "Input: " + inputPath, sx + 16, 152, COL_MUTED);

        drawText(ren, fontSm, "Controller Parameters:", sx + 16, 188, COL_TEXT);
        drawText(ren, fontSm, "• Discharge Rate: " + std::to_string(sim.cfg.rate) + " units/s", sx + 16, 212, COL_MUTED);
        drawText(ren, fontSm, "• Min / Max Green: " + std::to_string(sim.cfg.minG) + "s / " + std::to_string(sim.cfg.maxG) + "s", sx + 16, 234, COL_MUTED);
        drawText(ren, fontSm, "• Yellow Clearance: " + std::to_string(sim.cfg.yellow) + "s", sx + 16, 256, COL_MUTED);
        drawText(ren, fontSm, "• Lane Capacity: " + std::to_string(sim.cfg.cap) + " units", sx + 16, 278, COL_MUTED);

        drawText(ren, fontSm, "Vehicle Legend:", sx + 16, 318, COL_TEXT);
        fillRect(ren, {sx + 16, 344, 16, 12}, COL_BLUE);
        drawText(ren, fontSm, "CAR (1 unit)", sx + 40, 342, COL_MUTED);
        fillRect(ren, {sx + 16, 368, 24, 12}, COL_YELLOW);
        drawText(ren, fontSm, "BUS (2 units)", sx + 48, 366, COL_MUTED);
        fillRect(ren, {sx + 16, 392, 16, 12}, COL_RED);
        drawText(ren, fontSm, "EMG (Priority Preemption)", sx + 40, 390, COL_RED);

        drawText(ren, fontSm, "Shortcuts: [Space] Play/Pause", sx + 16, 434, COL_MUTED);
        drawText(ren, fontSm, "[Right Arrow] Step  |  [R] Reset", sx + 16, 454, COL_MUTED);

        if (!statusBanner.empty()) {
            drawText(ren, fontSm, statusBanner, sx + 16, by - 28, COL_AQUA);
        }

        for (const auto& b : buttons) {
            drawRectBorder(ren, b.rect, b.bg, COL_BORDER);
            drawText(ren, fontSm, b.label, b.rect.x, b.rect.y + (b.rect.h - 15) / 2, b.fg, 1, b.rect.w);
        }

        int mx = sx + sw + 16;
        int mw = W - mx - 20;
        int cw = (mw - 30) / 4;

        auto emg = sim.activeEmergency();
        std::string stStr = (sim.state == SignalState::GREEN)  ? "GREEN"
                          : (sim.state == SignalState::YELLOW) ? "YELLOW"
                                                               : "ALL RED";
        SDL_Color stCol = (sim.state == SignalState::GREEN)  ? COL_AQUA
                        : (sim.state == SignalState::YELLOW) ? COL_YELLOW
                                                             : COL_RED;

        std::string phaseLanesStr = "No Phase";
        if (!sim.activePhase().lanes.empty()) {
            phaseLanesStr = "";
            for (size_t i = 0; i < sim.activePhase().lanes.size(); ++i) {
                if (i > 0) phaseLanesStr += " , ";
                phaseLanesStr += sim.activePhase().lanes[i];
            }
        }

        auto drawKpi = [&](int idx, const std::string& title, const std::string& val,
                           const std::string& sub, SDL_Color accent) {
            int cx = mx + idx * (cw + 10);
            drawRectBorder(ren, {cx, 84, cw, 82}, COL_CARD, COL_BORDER);
            drawText(ren, fontSm, title, cx + 14, 92, COL_MUTED);
            drawText(ren, fontLg, val, cx + 14, 114, COL_TEXT);
            drawText(ren, fontSm, sub, cx + 14, 144, accent);
        };

        drawKpi(0, "SIMULATION CLOCK", std::to_string(sim.now) + " SEC", "Cleared: " + std::to_string(sim.cleared.size()) + " veh", COL_AQUA);
        drawKpi(1, "ACTIVE PHASE", "PHASE " + std::to_string(sim.activePhase().id), phaseLanesStr, COL_BLUE);
        drawKpi(2, "SIGNAL STATE", stStr, "Timer: " + std::to_string(sim.stateTimer) + "s", stCol);
        drawKpi(3, "EMERGENCY TRACKER", emg ? "EMG #" + std::to_string(emg->id) : "CLEAR",
                emg ? ("Waiting on " + emg->lane) : "No active request", emg ? COL_RED : COL_MUTED);

        SDL_Rect mapPanel{mx, 178, mw, 310};
        drawRectBorder(ren, mapPanel, COL_PANEL, COL_BORDER);
        drawText(ren, fontSm, "LIVE INTERSECTION TOPOLOGY", mx + 16, 190, COL_AQUA);

        SDL_Rect roadBox{mx + 16, 216, mw - 32, 258};
        fillRect(ren, roadBox, {8, 25, 44, 255});

        int icx = roadBox.x + roadBox.w / 2;
        int icy = roadBox.y + roadBox.h / 2;

        fillRect(ren, {icx - 85, roadBox.y, 170, roadBox.h}, {24, 48, 67, 255});
        fillRect(ren, {roadBox.x, icy - 60, roadBox.w, 120}, {24, 48, 67, 255});

        SDL_SetRenderDrawColor(ren, 85, 115, 138, 255);
        SDL_RenderDrawLine(ren, icx, roadBox.y, icx, icy - 60);
        SDL_RenderDrawLine(ren, icx, icy + 60, icx, roadBox.y + roadBox.h);
        SDL_RenderDrawLine(ren, roadBox.x, icy, icx - 85, icy);
        SDL_RenderDrawLine(ren, icx + 85, icy, roadBox.x + roadBox.w, icy);

        drawRectBorder(ren, {icx - 85, icy - 60, 170, 120}, {14, 38, 58, 255}, {65, 102, 128, 255});
        drawText(ren, fontSm, "SMART JUNCTION", icx - 85, icy - 16, COL_MUTED, 1, 170);
        drawText(ren, fontSm, "PHASE " + std::to_string(sim.activePhase().id), icx - 85, icy + 4, COL_AQUA, 1, 170);

        drawText(ren, fontSm, "NORTH (N)", icx - 40, roadBox.y + 4, COL_MUTED, 1, 80);
        drawText(ren, fontSm, "SOUTH (S)", icx - 40, roadBox.y + roadBox.h - 20, COL_MUTED, 1, 80);
        drawText(ren, fontSm, "WEST (W)", roadBox.x + 8, icy - 8, COL_MUTED);
        drawText(ren, fontSm, "EAST (E)", roadBox.x + roadBox.w - 68, icy - 8, COL_MUTED);

        for (char dir : {'N', 'S', 'E', 'W'}) {
            bool anyGreen = false;
            bool anyBlocked = false;
            std::vector<Vehicle> qCars;

            for (const auto& lid : sim.laneOrder) {
                if (!lid.empty() && lid[0] == dir) {
                    const auto& l = sim.lanes[lid];
                    if (sim.isLaneGreen(lid)) anyGreen = true;
                    if (sim.isLaneBlocked(l)) anyBlocked = true;
                    for (const auto& v : l.q) {
                        if (qCars.size() < 7) qCars.push_back(v);
                    }
                }
            }

            SDL_Color bulbCol = anyBlocked ? COL_RED : (anyGreen ? stCol : COL_RED);
            int bx = icx, byBulb = icy;
            if (dir == 'N') { bx = icx - 52; byBulb = icy - 70; }
            if (dir == 'S') { bx = icx + 52; byBulb = icy + 70; }
            if (dir == 'E') { bx = icx + 95; byBulb = icy - 36; }
            if (dir == 'W') { bx = icx - 95; byBulb = icy + 36; }
            drawCircle(ren, bx, byBulb, 8, bulbCol);

            for (size_t i = 0; i < qCars.size(); ++i) {
                const auto& v = qCars[i];
                SDL_Color vCol = (v.type == "EMG") ? COL_RED
                               : (v.type == "BUS") ? COL_YELLOW
                                                   : COL_BLUE;
                int offset = static_cast<int>(i) * 22;
                SDL_Rect vr{};
                if (dir == 'N') vr = {icx - 36, icy - 88 - offset, 18, v.type == "BUS" ? 18 : 12};
                if (dir == 'S') vr = {icx + 18, icy + 74 + offset, 18, v.type == "BUS" ? 18 : 12};
                if (dir == 'E') vr = {icx + 104 + offset, icy - 32, v.type == "BUS" ? 18 : 12, 18};
                if (dir == 'W') vr = {icx - 122 - offset, icy + 14, v.type == "BUS" ? 18 : 12, 18};
                fillRect(ren, vr, vCol);
            }
        }

        int botY = 500;
        int botH = H - botY - 20;
        int leftW = (mw * 56) / 100;
        int rightX = mx + leftW + 14;
        int rightW = mw - leftW - 14;

        drawRectBorder(ren, {mx, botY, leftW, botH}, COL_PANEL, COL_BORDER);
        drawText(ren, fontSm, "APPROACH LANE FIFO QUEUES", mx + 14, botY + 12, COL_AQUA);
        drawText(ren, fontSm, "Total Queued: " + std::to_string(sim.totalQueuedUnits()) + " units",
                 mx + leftW - 210, botY + 12, COL_MUTED, 2, 195);

        int cardW = (leftW - 42) / 2;
        for (size_t i = 0; i < sim.laneOrder.size(); ++i) {
            const auto& lid = sim.laneOrder[i];
            const auto& l = sim.lanes[lid];
            int col = static_cast<int>(i % 2);
            int row = static_cast<int>(i / 2);
            int lx = mx + 14 + col * (cardW + 14);
            int ly = botY + 42 + row * 72;
            if (ly + 64 > botY + botH - 8) break;

            bool blk = sim.isLaneBlocked(l);
            bool grn = sim.isLaneGreen(lid);
            SDL_Color cBg  = blk ? SDL_Color{58, 24, 38, 255} : grn ? SDL_Color{16, 60, 62, 255} : SDL_Color{9, 27, 46, 255};
            SDL_Color cBrd = blk ? COL_RED : grn ? COL_AQUA : COL_BORDER;

            drawRectBorder(ren, {lx, ly, cardW, 64}, cBg, cBrd);
            drawText(ren, fontMd, lid, lx + 10, ly + 6, COL_TEXT);

            std::string stLabel = blk ? "BLOCKED" : grn ? "OPEN (GREEN)" : "OPEN (RED)";
            SDL_Color stTxtCol  = blk ? COL_RED : grn ? COL_AQUA : COL_MUTED;
            drawText(ren, fontSm, stLabel, lx + 80, ly + 8, stTxtCol, 2, cardW - 90);

            int barW = cardW - 20;
            fillRect(ren, {lx + 10, ly + 30, barW, 6}, {25, 52, 74, 255});
            int fillW = (barW * std::min(l.units, sim.cfg.cap)) / std::max(1, sim.cfg.cap);
            fillRect(ren, {lx + 10, ly + 30, fillW, 6}, blk ? COL_RED : COL_AQUA);

            std::string frontInfo = l.q.empty()
                                        ? "Queue empty"
                                        : ("Front: #" + std::to_string(l.q.front().id) + " [" + l.q.front().type + "]");
            drawText(ren, fontSm, std::to_string(l.units) + "/" + std::to_string(sim.cfg.cap) + "u  |  " + frontInfo,
                     lx + 10, ly + 42, COL_MUTED);
        }

        drawRectBorder(ren, {rightX, botY, rightW, botH}, COL_PANEL, COL_BORDER);
        drawText(ren, fontSm, "CONTROLLER EXECUTION LOG", rightX + 14, botY + 12, COL_AQUA);

        int logY = botY + 42;
        for (const auto& entry : sim.uiLogs) {
            if (logY + 20 > botY + botH - 8) break;
            fillRect(ren, {rightX + 14, logY, 34, 18}, {22, 56, 82, 255});
            drawText(ren, fontSm, std::to_string(entry.ts), rightX + 14, logY + 1, COL_TEXT, 1, 34);
            drawText(ren, fontSm, entry.text, rightX + 56, logY + 1, entry.color);
            logY += 23;
        }

        SDL_RenderPresent(ren);
        SDL_Delay(16);
    }

    if (fontSm) TTF_CloseFont(fontSm);
    if (fontMd) TTF_CloseFont(fontMd);
    if (fontLg) TTF_CloseFont(fontLg);
    SDL_DestroyRenderer(ren);
    SDL_DestroyWindow(win);
    TTF_Quit();
    SDL_Quit();
    return 0;
}
#endif

// ============================================================================
// 6. MAIN ENTRY POINT (Cross-Platform)
// ============================================================================

int main(int argc, char* argv[]) {
    std::string inputPath  = "smart_traffic_input.txt";
    std::string outputPath = "smart_traffic_output.txt";
    int mode = 0; // 0 = GUI (default), 1 = Interactive Console, 2 = Silent Console

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--interactive" || arg == "-i") mode = 1;
        else if (arg == "--silent" || arg == "-s") mode = 2;
        else if (arg == "--gui" || arg == "-g") mode = 0;
        else if (!arg.empty() && arg[0] != '-') inputPath = arg;
    }

    if (mode == 1) return runConsoleMode(inputPath, outputPath, true);
    if (mode == 2) return runConsoleMode(inputPath, outputPath, false);
    return runGuiMode(inputPath, outputPath);
}