#!/usr/bin/env python3
"""Minimal JSON-RPC eth_call / eth_getCode / eth_getStorageAt helper for BSC, no web3 dependency."""
import sys, json, urllib.request
from Crypto.Hash import keccak

RPCS = [
    "https://bsc-dataseed.binance.org/",
    "https://bsc.publicnode.com",
    "https://bsc-dataseed1.defibit.io/",
]

def selector(sig):
    h = keccak.new(digest_bits=256, data=sig.encode())
    return "0x" + h.hexdigest()[:8]

def topic(sig):
    h = keccak.new(digest_bits=256, data=sig.encode())
    return "0x" + h.hexdigest()

def rpc(method, params, url=RPCS[0]):
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())

def eth_call(to, data, url=RPCS[0], block="latest"):
    r = rpc("eth_call", [{"to": to, "data": data}, block], url)
    if "error" in r:
        return None, r["error"]
    return r["result"], None

def eth_getCode(addr, url=RPCS[0]):
    r = rpc("eth_getCode", [addr, "latest"], url)
    return r.get("result")

def addr_arg(addr):
    return addr.lower().replace("0x","").rjust(64,"0")

def uint_arg(n):
    return format(n, 'x').rjust(64,"0")

def bytes32_arg(hexstr):
    return hexstr.lower().replace("0x","").rjust(64,"0")

def decode_address(result):
    if not result or result == "0x":
        return None
    return "0x" + result[-40:]

def decode_uint(result):
    if not result or result == "0x":
        return None
    return int(result, 16)

def decode_bool(result):
    if not result or result == "0x":
        return None
    return int(result, 16) != 0

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "selector":
        print(selector(sys.argv[2]))
    elif cmd == "topic":
        print(topic(sys.argv[2]))
    elif cmd == "call":
        to, data = sys.argv[2], sys.argv[3]
        url = sys.argv[4] if len(sys.argv) > 4 else RPCS[0]
        res, err = eth_call(to, data, url)
        print(json.dumps({"result": res, "error": err}))
    elif cmd == "code":
        print(eth_getCode(sys.argv[2]))
