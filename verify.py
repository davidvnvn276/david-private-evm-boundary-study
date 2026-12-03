"""Validate the saved private-EVM evidence offline. Python 3.10+, standard library."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

def require(ok, message):
    if not ok:
        raise ValueError(message)

def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

def hx(s):
    require(isinstance(s, str) and s.startswith("0x") and len(s) % 2 == 0, "byte string")
    return bytes.fromhex(s[2:])

def number(x):
    return int(x, 16)

def sha(b):
    return hashlib.sha256(b).hexdigest()

# Compact Ethereum Keccak-256 and RLP helpers (no external library).
MASK = (1 << 64) - 1
ROT = (0,1,62,28,27,36,44,6,55,20,3,10,43,25,39,41,45,15,21,8,18,2,61,56,14)
RC = (0x1,0x8082,0x800000000000808a,0x8000000080008000,0x808b,0x80000001,
      0x8000000080008081,0x8000000000008009,0x8a,0x88,0x80008009,0x8000000a,
      0x8000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,
      0x8000000000008002,0x8000000000000080,0x800a,0x800000008000000a,
      0x8000000080008081,0x8000000000008080,0x80000001,0x8000000080008008)

def rotate(x,n):
    return ((x<<n) | (x>>(64-n))) & MASK

def keccak(b):
    unit=136
    data=bytearray(b)+bytearray([1])
    data+=b"\0"*((-len(data))%unit)
    data[-1]|=128
    a=[0]*25
    for i in range(0,len(data),unit):
        for j in range(17):
            a[j]^=int.from_bytes(data[i+8*j:i+8*(j+1)],"little")
        for rc in RC:
            c=[a[x]^a[x+5]^a[x+10]^a[x+15]^a[x+20] for x in range(5)]
            d=[c[(x-1)%5]^rotate(c[(x+1)%5],1) for x in range(5)]
            t=[0]*25
            for y in range(5):
                for x in range(5):
                    z=x+5*y
                    t[y+5*((2*x+3*y)%5)]=rotate(a[z]^d[x],ROT[z])
            for y in range(5):
                for x in range(5):
                    a[x+5*y]=t[x+5*y]^((~t[(x+1)%5+5*y])&t[(x+2)%5+5*y])
            a[0]^=rc
    return b"".join(x.to_bytes(8,"little") for x in a[:4])

def rlp(x):
    if isinstance(x, int):
        return rlp(x.to_bytes((x.bit_length()+7)//8, "big"))
    if isinstance(x, bytes):
        require(len(x)<56, "short RLP field")
        return x if len(x)==1 and x[0]<128 else bytes([128+len(x)])+x
    body=b"".join(map(rlp,x))
    require(len(body)<56, "short RLP list")
    return bytes([192+len(body)])+body

def create_address(sender,nonce):
    return "0x"+keccak(rlp([hx(sender),nonce]))[-20:].hex()

def addr(x):
    require(len(hx(x))==20,"address")
    return x.lower()

def word(x):
    return x.to_bytes(32, "big")

def normalise_addresses(x):
    if isinstance(x,list):
        return [normalise_addresses(i) for i in x]
    if isinstance(x,dict):
        return {k:normalise_addresses(v) for k,v in x.items()}
    if isinstance(x,str) and x.startswith("0x") and len(x)==42:
        return x.lower()
    return x

class Archive:
    def __init__(self, data):
        self.rows={}
        ids=[]
        self.used=set()
        for row in data:
            k=(row["profile"],row["test"],row["step"])
            req,resp=row["request"],row["response"]
            require(k not in self.rows and req["id"]==resp["id"],"RPC identity/duplicate")
            require(req["jsonrpc"]==resp["jsonrpc"]=="2.0","RPC version")
            require(("result" in resp) != ("error" in resp),"RPC reply shape")
            ids.append(req["id"])
            self.rows[k]=row
        require(ids == list(range(1,len(ids)+1)), "RPC request order")

    def bind(self,p,c,s,m,params=None,error=False):
        k=(p,c,s)
        r=self.rows[k]
        q=r["request"]
        require(q["method"]==m and (params is None or normalise_addresses(q["params"])==normalise_addresses(params)),"RPC binding "+str(k))
        resp=r["response"]
        require(("error" in resp)==error,"unexpected outcome "+str(k))
        self.used.add(k)
        return q["id"],q["params"],resp["error" if error else "result"]

    def val(self,*args,**kw):
        return self.bind(*args,**kw)[2]

    def joined(self,p,c,s,hash_):
        ir,_,r=self.bind(p,c,s+".receipt","eth_getTransactionReceipt",[hash_])
        it,_,t=self.bind(p,c,s+".tx","eth_getTransactionByHash",[hash_])
        require(r["transactionHash"]==hash_==t["hash"],"receipt/tx hash")
        for key in ["blockHash","blockNumber","transactionIndex","from","to"]:
            require(r[key]==t[key],"receipt/tx "+key)
        require(ir<it,"receipt then transaction lookup")
        return r,t

def verify_capture(directory):
    root=Path(directory)
    summary=load(root/"results.json")
    comp=load(root/"approval-book-compiled.json")
    meta=load(root/"environment.json")
    require(summary["hardfork"] in ("cancun","prague"),"hardfork")
    require(meta["hardhat"]=="2.29.1" and meta["edr"]=="0.12.0-next.23" and meta["ethers"]=="5.8.0","engine identity")
    require(comp["compiler"]==meta["solc"] and comp["compiler"].startswith("0.8.26+"),"compiler identity")
    require(comp["settings"]["evmVersion"]=="cancun", "fixture compiler target")
    require(keccak(b"").hex()=="c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470","Ethereum Keccak vector")
    capture=load(root/"rpc.json")
    a=Archive(capture)
    profiles={"baseline":31337,"relaxed":31337,"ledger_a":31337,"ledger_b":31338}
    accounts={}
    require(summary["chainIds"]==profiles,"chain IDs in summary")
    for p,chain in profiles.items():
        require(number(a.val(p,"setup","chain.id","eth_chainId",[]))==chain,"actual chain ID")
        require(a.val(p,"setup","client.version","web3_clientVersion",[])==meta["engineTitle"],"client version")
        accounts[p]=list(map(addr,a.val(p,"setup","accounts","eth_accounts",[])))

    rows=[]
    selected_metering=None
    for p in ("baseline","relaxed"):
        sender=accounts[p][0]
        for dimension, sizes in (("runtime",range(24575,24578)),("initcode",range(49151,49154))):
            for size in sizes:
                c=dimension+"_"+str(size)
                n=number(a.val(p,c,"nonce.before","eth_getTransactionCount",[sender,"latest"]))
                h=a.val(p,c,"height.before","eth_blockNumber",[])
                contract=create_address(sender,n)
                require(a.val(p,c,"code.before","eth_getCode",[contract,h])=="0x","clean address")
                expected_rejection=p=="baseline" and c=="initcode_49153"
                expected_failure=p=="baseline" and c=="runtime_24577"
                _,args,result=a.bind(p,c,"submit","eth_sendTransaction",error=expected_rejection)
                require(len(args)==1 and set(args[0])=={"from","data","gas"},"deployment params")
                tx=args[0]
                require(addr(tx["from"])==sender and number(tx["gas"])==12000000,"controlled sender and gas")
                raw=hx(tx["data"])
                require(raw[0]==97 and raw[3]==97 and raw[12:15]==b"\x60\0\xf3","initcode prefix")
                run_bytes=int.from_bytes(raw[1:3],"big")
                start=int.from_bytes(raw[4:6],"big")
                require(raw[6:9]==b"\x60\0\x39" and raw[9]==97 and number("0x"+raw[10:12].hex())==run_bytes,"CODECOPY/RETURN recipe")
                runtime=raw[start:start+run_bytes]
                require(start==15 and len(runtime)==run_bytes,"runtime slice")
                require(runtime[:10]==bytes.fromhex("602a60005260206000f3") and not any(runtime[10:]),"fixture code returns 42")
                require(not any(raw[start+run_bytes:]),"initcode padding")
                require((run_bytes,len(raw))==((size,size+15) if dimension=="runtime" else (10,size)),"byte-size dimension")
                h2=a.val(p,c,"height.after","eth_blockNumber",[])
                n2=number(a.val(p,c,"nonce.after","eth_getTransactionCount",[sender,"latest"]))
                live=hx(a.val(p,c,"code.after","eth_getCode",[contract,h2]))
                used=None
                if expected_rejection:
                    require(result["code"]==-32602 and "49152" in result["message"] and "49153" in result["message"],"initcode admission error")
                    require(h==h2 and n==n2 and not live,"rejection has no mining/state change")
                    outcome="submission-rejected"
                else:
                    r,t=a.joined(p,c,"deploy",result)
                    require(t["input"]==tx["data"] and t["from"]==sender and t["to"] is None and not r["logs"],"creation tx/receipt")
                    require(number(t["nonce"])==n and n2==n+1 and number(h2)==number(h)+1,"mined transition")
                    require(r["blockNumber"]==h2 and number(t["gas"])==12000000,"mined block/gas")
                    used=number(r["gasUsed"])
                    if p=="baseline" and c=="initcode_49152":
                        nonzero=sum(b!=0 for b in raw)
                        floor=21000+10*(len(raw)+3*nonzero)
                        require(nonzero==18 and floor==513060, "EIP-7623 floor rebuilt from the creation bytes")
                        require(used==(513060 if summary["hardfork"]=="prague" else 254920), "observed gas for exact initcode boundary")
                        selected_metering={"nonzeroBytes":nonzero,"calldataFloor":floor,"gasUsed":used}
                    if expected_failure:
                        require(r["status"]=="0x0" and not live and used==12000000,"runtime-limit failed receipt")
                        tr=a.val(p,c,"deploy.trace","debug_traceTransaction",[result,{"disableMemory":True,"disableStack":True,"disableStorage":True}])
                        require(tr["failed"] and tr["structLogs"][-1]["op"]=="RETURN","payload returned before deployment failed")
                        outcome="mined-failed"
                    else:
                        require(r["status"]=="0x1" and addr(r["contractAddress"])==contract and live==runtime,"real saved code")
                        got=a.val(p,c,"call.result","eth_call",[{"to":contract},h2])
                        require(hx(got)==word(42),"successful runtime call")
                        outcome="deployed"
                rows.append({"profile":p,"case":c,"initcodeBytes":len(raw),"intendedRuntimeBytes":run_bytes,
                    "actualRuntimeBytes":len(live),"initcodeSha256":sha(raw),"runtimeSha256":sha(live),
                    "gasUsed":used,"outcome":outcome})
    require(rows==summary["sizeTests"],"recomputed size table")
    pairs=list(zip(rows[:6],rows[6:]))
    require(all(x["initcodeSha256"]==y["initcodeSha256"] for x,y in pairs),"identical inputs across policy profiles")

    code={}
    reads={}
    contract=None
    deploy_data="0x"+comp["evm"]["bytecode"]["object"]
    for p in ("ledger_a","ledger_b"):
        operator,viewer=accounts[p][:2]
        require(operator!=viewer,"distinct user roles")
        c="isolation"
        _,params,hash_=a.bind(p,c,"deploy.submit","eth_sendTransaction")
        require(params==[{"from":operator,"data":deploy_data,"gas":"0xb71b00"}],"fixture deployment calldata")
        r,t=a.joined(p,c,"deploy",hash_)
        require(r["status"]=="0x1" and t["input"]==deploy_data and t["to"] is None,"fixture deployment")
        target=create_address(operator,number(t["nonce"]))
        require(number(t["nonce"])==0 and target==addr(r["contractAddress"]),"fixture CREATE address")
        if contract is None: contract=target
        require(target==contract,"same address across two fresh ledgers")
        code[p]=hx(a.val(p,c,"deploy.code","eth_getCode",[target,r["blockNumber"]]))
        getter="0x"+keccak(b"approvalTotal()")[:4].hex()
        read_params=[{"from":viewer,"to":target,"data":getter},"latest"]
        for phase in ("initial","after_a","after_b")+(("after_denied",) if p=="ledger_a" else ()):
            id_,_,value=a.bind(p,c,phase+".total","eth_call",read_params)
            reads[p,phase]=(id_,number(value))
        slot=a.val(p,c,"final.slot","eth_getStorageAt",[target,"0x0","latest"])
        require(hx(slot)==word(reads[p,"after_b"][1]),"independent last storage read")
    require(bool(code["ledger_a"]) and code["ledger_a"]==code["ledger_b"],"same actual deployed code")
    ids={}
    for p,label,who,value,status in (
        ("ledger_a","authorised",0,42,1),("ledger_a","denied",1,99,0),("ledger_b","authorised",0,17,1)
    ):
        setter="0x"+(keccak(b"setTotal(uint256)")[:4]+word(value)).hex()
        sender=accounts[p][who]
        request_id,_,hash_=a.bind(p,"isolation",label+".submit","eth_sendTransaction",
          [{"from":sender,"to":contract,"data":setter,"gas":"0xb71b00"}])
        ids[p,label]=request_id
        r,t=a.joined(p,"isolation",label,hash_)
        require(number(r["status"])==status and t["input"]==setter and addr(t["to"])==contract
                and addr(t["from"])==sender,"write receipt")
        require(len(r["logs"])==status,"event count for write")
        if status:
            log=r["logs"][0]
            require(addr(log["address"])==contract and log["transactionHash"]==hash_ and log["blockHash"]==r["blockHash"],"event identity")
            require(list(map(hx,log["topics"]))==[keccak(b"ApprovalRecorded(address,uint256,uint256)"),bytes(12)+hx(sender)],"event signature/author")
            require(hx(log["data"])==word(0)+word(value),"event totals")
    for p in ("ledger_a","ledger_b"):
        require(reads[p,"initial"][0] < ids["ledger_a","authorised"] < reads[p,"after_a"][0]
            < ids["ledger_a","denied"] < ids["ledger_b","authorised"] < reads[p,"after_b"][0],"cross-ledger temporal order")
    require(ids["ledger_a","denied"] < reads["ledger_a","after_denied"][0] < ids["ledger_b","authorised"],"denied read order")
    def pair(phase): return [reads[p,phase][1] for p in ("ledger_a","ledger_b")]
    flow={"initial":pair("initial"),"afterA":pair("after_a"),
          "afterDenied":[reads["ledger_a","after_denied"][1],reads["ledger_b","after_a"][1]],"afterB":pair("after_b")}
    require(flow=={"initial":[0,0],"afterA":[42,0],"afterDenied":[42,0],"afterB":[42,17]},"observed ledger transition")
    require(summary["isolation"]=={"address":contract,"runtimeSha256":sha(code["ledger_a"]),
       "deploymentCount":2,"authorisedWrites":2,"rejectedWrites":1,"viewerReads":pair("after_b"),"steps":flow},"recomputed isolation summary")
    require(a.used==set(a.rows),"every saved call used")
    return {"hardfork":summary["hardfork"],"sizeTests":len(rows),"rpcPairs":len(a.rows),"isolation":flow,
        "metering":selected_metering, "receipts":len([x for x in capture if x["request"]["method"]=="eth_getTransactionReceipt"]),
        "outcomes":[(r["profile"],r["case"],r["outcome"]) for r in rows]}

def verify_manifest():
    manifest = ROOT/"SHA256SUMS.txt"
    listed=set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        expected, path=line.split("  ",1)
        relative=Path(path)
        require(not relative.is_absolute() and ".." not in relative.parts and path not in listed,"manifest path")
        f=ROOT/relative
        require(f.is_file() and not f.is_symlink() and sha(f.read_bytes())==expected,"checksum "+path)
        listed.add(path)
    return len(listed)

def verify_upstream():
    data=load(ROOT/"evidence/upstream/rayls-cli-excerpts.json")
    expected="c356f9211b168c643d8f25d26df709af7dc4dd92"
    require({s["kind"] for s in data}=={"compose-generator","stack-manager"},"upstream capture inventory")
    for s in data:
        require(s["commit"]==expected and ("/blob/"+expected+"/") in s["url"],"source pin")
        require(len(bytes.fromhex(s["gitBlobSha1"]))==20,"connector git blob identity")
    snippets={s["kind"]:"\n".join(s["lines"].values()) for s in data}
    require('getAxylPrivacyNodeServices([]string{"a"}, local)' in snippets["compose-generator"],"one requested participant")
    require('rayls-privacy-axyl:latest' in snippets["compose-generator"],"tag in generator")
    require('generatePrivacyNodeOnlyCompose(local)' in snippets["stack-manager"],"standalone workflow")
    return len(data)

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--compare",type=Path,nargs="+",help="Verify fresh run directories and compare semantic results to the saved runs.")
    args=parser.parse_args()
    count=verify_manifest()
    source_count=verify_upstream()
    captures=[verify_capture(ROOT/"evidence"/x) for x in ("local","prague")]
    require([x["hardfork"] for x in captures]==["cancun","prague"],"recorded fork labels")
    require(captures[0]["outcomes"]==captures[1]["outcomes"],"cross-fork qualitative equivalence")
    for cur in args.compare or []:
        fresh=verify_capture(cur)
        saved=next(x for x in captures if x["hardfork"]==fresh["hardfork"])
        require(fresh==saved,"fresh replay disagrees with saved experiment")
        print("PASS: fresh",fresh["hardfork"],"replay matches saved outcomes and control")
    print("PASS:",count,"manifest entries;",source_count,"pinned source excerpts")
    for x in captures:
        print("PASS:",x["hardfork"],x["sizeTests"],"size cases,",x["rpcPairs"],"RPC pairs,",
            x["receipts"],"receipts; isolation and authorisation controls reconciled")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("FAIL:", e, file=sys.stderr)
        raise SystemExit(1)
