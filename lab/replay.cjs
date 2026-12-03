'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { fork } = require('node:child_process');
const { createRequire } = require('node:module');
const { utils } = require('ethers');
const solc = createRequire(require.resolve('hardhat/package.json'))('solc');

const root = path.resolve(__dirname, '..');
const out = path.resolve(process.argv[2] || path.join(root, 'replay-output'));
const hardfork = process.argv[3] || 'cancun';
assert(['cancun','prague'].includes(hardfork), 'Use cancun or prague as the optional second argument.');
const profiles = ['baseline', 'relaxed', 'ledger_a', 'ledger_b'];
const classic = '602a60005260206000f3';
const twentyFour = [24575, 24576, 24577];
const fortyEight = [49151, 49152, 49153];
const gas = '0xb71b00'; // 12,000,000; same transaction gas cap in both profiles.
const word = value => utils.hexZeroPad(utils.hexlify(value), 32);
const sha = hex => crypto.createHash('sha256').update(Buffer.from(hex.slice(2), 'hex')).digest('hex');
const hexLength = hex => (hex.length - 2) / 2;
const eqaddr = (a, b) => a.toLowerCase() === b.toLowerCase();
let id = 0;
const requests = [];
const workers = {};

function start(profile) {
  const child = fork(path.join(__dirname, 'worker.cjs'), [], {
    cwd: root,
    env: {...process.env, HARDHAT_NETWORK:'hardhat', DAVID_EVM_LAB_PROFILE:profile, DAVID_EVM_LAB_FORK:hardfork},
    stdio: ['ignore', 'inherit', 'inherit', 'ipc'],
  });
  workers[profile] = child;
}

function respond(profile, test, step, method, params = []) {
  const child = workers[profile];
  const key = ++id;
  const request = { jsonrpc:'2.0', id:key, method, params };
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      clean();
      reject(new Error(profile + ' timed out at ' + step));
    }, 15000);
    const clean = () => {
      clearTimeout(timer);
      child.off('message', got);
      child.off('exit', failed);
    };
    function got(reply) {
      if (reply.id !== key) return;
      clean();
      const response = { jsonrpc:'2.0', ...reply };
      requests.push({profile, test, step, request, response});
      resolve(response);
    }
    function failed(code, sig) {
      clean();
      reject(new Error(profile + ' exited: ' + code + ' ' + sig));
    }
    child.on('message', got);
    child.once('exit', failed);
    child.send({id:key, method, params});
  });
}

async function rpc(...args) {
  const r = await respond(...args);
  if (r.error) throw new Error(args.slice(0,4).join(' | ') + ' | ' + r.error.message);
  return r.result;
}

function fixture(runtimeBytes, initBytes) {
  const i2 = n => n.toString(16).padStart(4, '0');
  const prefix = '61'+i2(runtimeBytes)+'61000f60003961'+i2(runtimeBytes)+'6000f3';
  const runtime = classic + '00'.repeat(runtimeBytes - classic.length / 2);
  const calc = (prefix.length + runtime.length) / 2;
  return {data:'0x' + prefix + runtime + '00'.repeat(initBytes - calc), runtime:'0x'+runtime};
}

async function mined(profile, test, part, hash) {
  const receipt = await rpc(profile, test, part+'.receipt', 'eth_getTransactionReceipt', [hash]);
  assert(receipt);
  const tx = await rpc(profile, test, part+'.tx', 'eth_getTransactionByHash', [hash]);
  assert.equal(tx.hash, hash);
  assert.equal(receipt.transactionHash, hash);
  assert.equal(tx.blockHash, receipt.blockHash);
  return {receipt, tx};
}

async function runCase(profile, kind, runtimeBytes, initBytes, sender) {
  const key = kind+'_'+(kind === 'runtime' ? runtimeBytes : initBytes);
  const built = fixture(runtimeBytes, initBytes);
  const nonce = await rpc(profile,key,'nonce.before','eth_getTransactionCount',[sender,'latest']);
  const height = await rpc(profile,key,'height.before','eth_blockNumber');
  const target = utils.getContractAddress({from:sender, nonce});
  assert.equal(await rpc(profile,key,'code.before','eth_getCode',[target,height]),'0x');
  const sub = await respond(profile,key,'submit','eth_sendTransaction',[{from:sender,data:built.data,gas}]);

  let outcome, gasUsed = null, runtimeAtAddress;
  const after = await rpc(profile,key,'height.after','eth_blockNumber');
  const nextNonce = await rpc(profile,key,'nonce.after','eth_getTransactionCount',[sender,'latest']);
  runtimeAtAddress = await rpc(profile,key,'code.after','eth_getCode',[target,after]);
  if (sub.error) {
    assert.equal(after, height);
    assert.equal(nextNonce, nonce);
    assert.equal(runtimeAtAddress,'0x');
    outcome = 'submission-rejected';
  } else {
    const {receipt, tx} = await mined(profile,key,'deploy',sub.result);
    assert.equal(tx.input,built.data);
    assert.equal(tx.to,null);
    assert.equal(tx.nonce,nonce);
    assert.equal(parseInt(nextNonce,16),parseInt(nonce,16)+1);
    assert.equal(parseInt(after,16),parseInt(height,16)+1);
    gasUsed = Number(BigInt(receipt.gasUsed));
    outcome = receipt.status === '0x1' ? 'deployed' : 'mined-failed';
    if (outcome === 'deployed') {
      assert(eqaddr(receipt.contractAddress,target));
      assert.equal(runtimeAtAddress,built.runtime);
      const ret = await rpc(profile,key,'call.result','eth_call',[{to:target},receipt.blockNumber]);
      assert.equal(ret,word(42));
    } else {
      assert.equal(receipt.status,'0x0');
      assert.equal(runtimeAtAddress,'0x');
      assert.deepEqual(receipt.logs,[]);
      if (kind === 'runtime') {
        const trace = await rpc(profile,key,'deploy.trace','debug_traceTransaction',[
          sub.result, {disableMemory:true,disableStack:true,disableStorage:true}
        ]);
        assert.equal(trace.failed,true);
        assert(trace.structLogs.some(s => s.op === 'RETURN'));
      }
    }
  }
  return {
    profile, case:key, initcodeBytes:initBytes, intendedRuntimeBytes:runtimeBytes,
    actualRuntimeBytes:hexLength(runtimeAtAddress), initcodeSha256:sha(built.data),
    runtimeSha256:sha(runtimeAtAddress), gasUsed, outcome,
  };
}

function compile() {
  const name = 'ApprovalBook.sol';
  const source = fs.readFileSync(path.join(__dirname,name),'utf8').replace(/\r\n/g, '\n');
  const input = {language:'Solidity', sources:{[name]:{content:source}},
    settings:{evmVersion:'cancun', optimizer:{enabled:true,runs:200},
      metadata:{bytecodeHash:'none'},
      outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.immutableReferences']}}}};
  const compiled = JSON.parse(solc.compile(JSON.stringify(input)));
  assert.equal((compiled.errors || []).filter(e => e.severity==='error').length,0);
  return {compiler:solc.version(),settings:input.settings, ...compiled.contracts[name].ApprovalBook};
}

async function isolate(accounts) {
  const compiled = compile();
  const code = '0x' + compiled.evm.bytecode.object;
  const abi = new utils.Interface(compiled.abi);
  const ledgers = ['ledger_a','ledger_b'];
  const address = {};
  const codeAt = {};
  const balance = async (p, step, from = accounts[p][1]) => {
    const ret = await rpc(p,'isolation',step,'eth_call',[{
      from, to:address[p], data:abi.encodeFunctionData('approvalTotal')
    },'latest']);
    return Number(BigInt(ret));
  };
  for (const p of ledgers) {
    const hash = await rpc(p,'isolation','deploy.submit','eth_sendTransaction',[
      {from:accounts[p][0],data:code,gas}
    ]);
    const {receipt} = await mined(p,'isolation','deploy',hash);
    assert.equal(receipt.status,'0x1');
    address[p]=receipt.contractAddress;
    codeAt[p] = await rpc(p,'isolation','deploy.code','eth_getCode',[address[p],receipt.blockNumber]);
    assert.notEqual(codeAt[p],'0x');
    assert.equal(await balance(p,'initial.total'),0);
  }
  assert(eqaddr(address.ledger_a,address.ledger_b));
  assert.equal(codeAt.ledger_a,codeAt.ledger_b);

  async function change(p, label, idx, value, ok) {
    const hash = await rpc(p,'isolation',label+'.submit','eth_sendTransaction',[{
      from:accounts[p][idx],to:address[p],data:abi.encodeFunctionData('setTotal',[value]),gas
    }]);
    const {receipt} = await mined(p,'isolation',label,hash);
    assert.equal(receipt.status,ok?'0x1':'0x0');
    if (ok) {
      assert.equal(receipt.logs.length,1);
      const log = abi.parseLog(receipt.logs[0]);
      assert.equal(log.name,'ApprovalRecorded');
      assert(eqaddr(log.args.author,accounts[p][idx]));
      assert.equal(log.args.oldTotal.toNumber(),0);
      assert.equal(log.args.newTotal.toNumber(),value);
    } else assert.deepEqual(receipt.logs,[]);
  }

  await change('ledger_a','authorised',0,42,true);
  const aAfterA = await balance('ledger_a','after_a.total');
  const bAfterA = await balance('ledger_b','after_a.total');
  await change('ledger_a','denied',1,99,false);
  const aAfterDenied = await balance('ledger_a','after_denied.total');
  await change('ledger_b','authorised',0,17,true);
  const aAfterB = await balance('ledger_a','after_b.total');
  const bAfterB = await balance('ledger_b','after_b.total');
  const aSlot = await rpc('ledger_a','isolation','final.slot','eth_getStorageAt',[address.ledger_a,'0x0','latest']);
  const bSlot = await rpc('ledger_b','isolation','final.slot','eth_getStorageAt',[address.ledger_b,'0x0','latest']);
  assert.deepEqual([aAfterA,bAfterA,aAfterDenied,aAfterB,bAfterB,Number(BigInt(aSlot)),Number(BigInt(bSlot))],
    [42,0,42,42,17,42,17]);
  return {
    artifact:compiled, address:address.ledger_a, runtimeSha256:sha(codeAt.ledger_a),
    deploymentCount:ledgers.length, authorisedWrites:2, rejectedWrites:1, viewerReads:[42,17],
    steps:{initial:[0,0],afterA:[aAfterA,bAfterA],afterDenied:[aAfterDenied,bAfterA],afterB:[aAfterB,bAfterB]}
  };
}

function save(file, data) {
  fs.writeFileSync(path.join(out,file),JSON.stringify(data,null,2)+'\n');
}

async function main() {
  if (!fs.existsSync(out)) fs.mkdirSync(out, {recursive:true});
  if (fs.readdirSync(out).length !== 0) throw new Error('Choose a new empty output directory: ' + out);
  const accounts = {}, ids = {}, versions = {};
  try {
    for (const p of profiles) {
      start(p);
      ids[p] = Number(BigInt(await rpc(p,'setup','chain.id','eth_chainId')));
      versions[p] = await rpc(p,'setup','client.version','web3_clientVersion');
      accounts[p] = await rpc(p,'setup','accounts','eth_accounts');
    }
    assert.deepEqual(ids,{baseline:31337,relaxed:31337,ledger_a:31337,ledger_b:31338});
    assert(profiles.every(p => versions[p] === versions.baseline));
    assert(profiles.every(p => accounts[p][0] === accounts.baseline[0]));
    const rows=[];
    for (const p of ['baseline','relaxed']) {
      for (const n of twentyFour) rows.push(await runCase(p,'runtime',n,n+15,accounts[p][0]));
      for (const n of fortyEight) rows.push(await runCase(p,'initcode',10,n,accounts[p][0]));
    }
    const isolation = await isolate(accounts);
    const artifact = isolation.artifact;
    delete isolation.artifact;
    const summary = {
      fixture:'DAVID private EVM portability lab v1', hardfork, chainIds:ids,
      isolation, sizeTests:rows,
    };
    const meta = {
      engineTitle:versions.baseline, node:process.version, os:process.platform, arch:process.arch,
      hardhat:require('hardhat/package.json').version, edr:JSON.parse(fs.readFileSync(path.join(path.dirname(require.resolve('@nomicfoundation/edr')),'package.json'))).version,
      ethers:require('ethers/package.json').version, solc:artifact.compiler,
      capturedAtUtc:new Date().toISOString(), execution:'local child-process IPC; no HTTP or live RPC calls',
    };
    save('environment.json',meta);
    save('approval-book-compiled.json',artifact);
    save('rpc.json',requests);
    save('results.json',summary);
    console.log(JSON.stringify({results:rows.map(r=>[r.profile,r.case,r.outcome,r.gasUsed]), isolation, recordedCalls:requests.length},null,2));
  } finally {
    for (const p of Object.values(workers)) p.kill();
  }
}

main().catch(e => { console.error(e); process.exitCode=1; });
