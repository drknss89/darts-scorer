import json
K, C = 1.265, 100           # measured: download per listener per action ~= 1.265 x match bytes + ~100 (JSON escaping + protocol)
def game(name, base, per_leg, actions_per_leg, legs, listeners, old=False):
    g = per_leg / actions_per_leg; N = int(actions_per_leg * legs)
    tot = 0; size = base; peak = 0
    for a in range(N):
        size = base + g * a; peak = size
        if old: tot += listeners * (K * size * (1 + min(a, 20)) + C)   # old client: match + up to 20 full snapshots
        else: tot += listeners * (K * size + C)
    return dict(name=name, actions=N, final_match_kb=round(peak/1000, 1), download_mb=round(tot/1e6, 2), games_per_10gb=int(10e9 // tot))
rows = [
 game("2p 501, best of 5 legs (4 played), pub level, host+1 phone", 800, 1425, 24, 4, 2),
 game("2p Cricket, best of 5 (4 played), pub level, host+1 phone", 800, 2597, 41, 4, 2),
 game("2p 501 best of 5, + 2 spectators", 800, 1425, 24, 4, 4),
 game("8p 501, best of 3 (2.5 played), host+2 phones+1 spectator", 3000, 5279, 90, 2.5, 4),
 game("8p Cricket, best of 3 (2.5 played), host+2 phones+1 spectator", 3000, 12435, 164, 2.5, 4),
 game("LONGEST 2p 501, 15 sets x 15 legs (225 legs), pub, host+1 phone", 800, 1425, 24, 225, 2),
 game("LONGEST 2p Cricket, 15x15 (225 legs) - stops at 400 KB cap after ~154 legs", 800, 2597, 41, 153, 2),
 game("8p Cricket until the 400 KB cap (~32 legs)", 3000, 12435, 164, 31.9, 4),
 game("OLD CLIENT (production) 2p 501 best of 5, host+1 phone", 800, 1425, 24, 4, 2, old=True),
]
for r in rows: print(json.dumps(r))
json.dump(rows, open("/tmp/p4/projections.json", "w"), indent=1)
