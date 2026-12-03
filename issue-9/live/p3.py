import sys; sys.path.insert(0,"/tmp/live")
from common import *
C=creds(); run=C["run"]
ta,ua,_=token(C["acc"]["a"]); tb,ub,_=token(C["acc"]["b"])
den=lambda s: s in (401,403)
G1=f"QA{run.upper()}"  # own test game id (not a valid 4-char code, can't collide with real games)
P1=f"qa-{run}"
# unauthenticated
for path in ["games","users","players",f"users/{ua}",f"games/{G1}"]:
  s,_=db("GET",path); ok("L8",f"unauthenticated read of /{path.split('/')[0]}{'/…' if '/' in path else ''} denied",den(s),s)
s,_=db("PUT",f"games/{G1}",json={"probe":1}); ok("L8","unauthenticated write to games/… denied",den(s),s)
s,_=db("PUT",f"players/{P1}",json={"probe":1}); ok("L8","unauthenticated write to players/… denied",den(s),s)
s,_=db("PUT",f"users/{ua}/name",json="x"); ok("L8","unauthenticated write to users/{uid} denied",den(s),s)
# cross-account users
s,_=db("GET",f"users/{ua}",tb); ok("L8","account B cannot read account A's users/{uid}",den(s),s)
s,_=db("PUT",f"users/{ua}/name",tb,json="hijack"); ok("L8","account B cannot write account A's users/{uid}",den(s),s)
s,_=db("GET",f"users/{ua}/history",tb); ok("L8","account B cannot read account A's history",den(s),s)
s,_=db("GET","users",tb); ok("L8","no account can list /users",den(s),s)
s,v=db("GET",f"users/{ub}",tb); ok("L8","account reads its own users/{uid}",s==200 and v,s)
# games boundaries (own records only)
s,_=db("PUT",f"games/{G1}",ta,json={"state":{"probe":"A"},"claims":{"0":"devA"}}); ok("L8","signed-in account can create a game record",s==200,s)
s,_=db("PUT",f"games/{G1}/state",tb,json={"probe":"overwritten by B"}); r=db("GET",f"games/{G1}/state",ta)[1]
ok("L8","(boundary) account B can NOT overwrite a game created by A",not(s==200 and r=={"probe":"overwritten by B"}),f"status {s}, state now {r}")
s,_=db("PUT",f"games/{G1}/claims/0",tb,json="devB"); ok("L8","(boundary) account B can NOT steal A's player claim",s!=200,s)
s,_=db("DELETE",f"games/{G1}",tb); r=db("GET",f"games/{G1}",ta)[1]; ok("L8","(boundary) account B can NOT delete A's game",not(s==200 and r is None),f"status {s}, exists after: {r is not None}")
# enumeration without exposing data: equalTo on a key that can't exist
s,v=db("GET","games",tb,params={"orderBy":'"$key"',"equalTo":f'"ZZ{run}NONE"'}); ok("L8","(boundary) /games can NOT be queried/listed at the parent",den(s) or s==400,f"status {s} → {'parent read allowed (listing possible)' if s==200 else 'denied'}")
# parent-level multi-path write touching only own test key
s,_=db("PATCH","games",tb,json={f"{G1}X":{"probe":1}}); ok("L8","(boundary) multi-path write at /games parent denied",den(s),f"status {s}")
db("DELETE",f"games/{G1}X",tb)
# size / shape validation
big="x"*200000
s,_=db("PUT",f"games/{G1}Y/state",tb,json=big); ok("L8","(validation) 200 KB junk string rejected under games/",s!=200,f"status {s}")
db("DELETE",f"games/{G1}Y",tb)
s,_=db("PUT",f"games/{G1}Z/zzz",tb,json={"not":"a game"}); ok("L8","(validation) arbitrary non-game data rejected under games/",s!=200,f"status {s}")
db("DELETE",f"games/{G1}Z",tb)
# players
s,_=db("PUT",f"players/{P1}",ta,json={"name":"QA A","career":{"probe":1}}); ok("L8","signed-in account can write players/{pid}",s==200,s)
s,_=db("PUT",f"players/{P1}/career",tb,json={"probe":"B overwrote"}); r=db("GET",f"players/{P1}/career",ta)[1]
ok("L8","(boundary) account B can NOT overwrite A's players/{pid} career",not(s==200 and r=={"probe":"B overwrote"}),f"status {s}, career now {r}")
s,_=db("GET","players",tb,params={"orderBy":'"$key"',"equalTo":f'"ZZ{run}NONE"'}); ok("L8","(boundary) /players can NOT be listed",den(s) or s==400,f"status {s}")
# rules file readable? (needs admin)
s,_=db("GET",".settings/rules",tb); ok("L8","rules not readable by a signed-in user",den(s),s)
# cleanup own test records
for pth in [f"games/{G1}",f"players/{P1}"]:
  s,_=db("DELETE",pth,ta); print("cleanup",pth,s)
save("p3")
