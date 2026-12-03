import json
K, C = 1.265, 100          # download per listener per action ~= 1.265 x state bytes + ~100 (measured in Phase 4)
KB, KEEP = 40, 40          # archive block size / entries kept (Phase 4B)
def game(name, base, per_leg, apl, legs, listeners, epa=1.0):
    """epa: turn-log entries per action (~1). Each block is downloaded once per listener (escaped, x1.34 measured)."""
    g = per_leg / apl; N = int(apl * legs); tot = 0; peak = 0
    for a in range(N):
        e = int(a * epa); n = max(0, (e - KEEP) // KB); act_e = e - n * KB
        active = base + act_e * g / epa
        peak = max(peak, active)
        tot += listeners * (K * active + C)
    full = base + g * N
    tot += listeners * 1.34 * (g * N)                       # blocks: each arrives once on each listener
    v4 = 0
    for a in range(N): v4 += listeners * (K * (base + g * a) + C)
    return dict(name=name, actions=N, full_kb=round(full/1000, 1), peak_state_kb=round(peak/1000, 1),
                download_mb_4b=round(tot/1e6, 2), download_mb_phase4=round(v4/1e6, 2), games_per_10gb=int(10e9 // tot))
rows = [
 game("2p 501, best of 5 legs (4 played), host+1 phone", 800, 1425, 24, 4, 2),
 game("2p 501 best of 5, + 2 spectators", 800, 1425, 24, 4, 4),
 game("2p Cricket, best of 5 (4 played), host+1 phone", 800, 2597, 41, 4, 2),
 game("8p 501, best of 3 (2.5 played), 3 devices + 1 spectator", 3000, 5279, 90, 2.5, 4),
 game("8p Cricket, best of 3 (2.5 played), 3 devices + 1 spectator", 3000, 12435, 164, 2.5, 4),
 game("LONGEST 2p 501, 15 sets x 15 legs (225 legs), host+1 phone", 800, 1425, 24, 225, 2),
 game("LONGEST 2p Cricket, 15 x 15 (225 legs), host+1 phone", 800, 2597, 41, 225, 2),
 game("8p Cricket, 225 legs at pub pace, 3 devices + 1 spectator", 3000, 12435, 164, 225, 4),
]
for r in rows: print(json.dumps(r))
json.dump(rows, open("/tmp/p4b/projections.json", "w"), indent=1)
