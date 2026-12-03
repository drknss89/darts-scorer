import sys; sys.path.insert(0,"/tmp/live")
from common import *
C=creds()
toks={k:token(C["acc"][k]) for k in "abc"}
ta=toks["a"][0]
for g in C.get("games",[]):
  s,v=db("GET",f"games/{g}",ta); 
  if v is not None: s2,_=db("DELETE",f"games/{g}",ta); print("game",g,"deleted",s2)
  else: print("game",g,"already gone")
  ok("CLEAN",f"test game {g} removed",db("GET",f"games/{g}",ta)[1] is None)
for k in "abc":
  t,uid,_=toks[k]
  for pth in [f"players/u:{uid}"]:
    s,v=db("GET",pth,t)
    if v is not None: print(pth,"exists → delete",db("DELETE",pth,t)[0])
  s,_=db("DELETE",f"users/{uid}",t); ok("CLEAN",f"account {k.upper()} users/{{uid}} data deleted",s==200 and db("GET",f"users/{uid}",t)[1] is None,s)
  r=requests.post(f"https://identitytoolkit.googleapis.com/v1/accounts:delete?key={API}",json={"idToken":t})
  ok("CLEAN",f"account {k.upper()} deleted from staging Auth",r.status_code==200 and token(C["acc"][k])[0] is None,r.status_code)
save("p4")
