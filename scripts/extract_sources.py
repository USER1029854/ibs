#!/usr/bin/env python3
"""
Extracts verified Etherscan/BscScan `getsourcecode` responses into real
source trees + metadata files. Handles both standard-json-input (multi-file,
double-brace) and legacy flattened single-file source formats.

Inputs are the raw API responses captured during the IBS token graph
investigation (BSC, chainid=56). Re-run against fresh API responses to
refresh this tree for any of the six verified contracts.
"""
import json
import os
import sys

SCRATCH = "/tmp/claude-0/-home-user-ibs/4c5f8a5f-9261-5e88-a33c-0579b10ddf2e/scratchpad"

TARGETS = [
    # (raw_json_file, dest_dir, label)
    ("token_src.json", "sources/token", "IBS Token"),
    ("pair_src.json", "sources/pair", "IBS/USDT PancakePair"),
    ("factory_src.json", "sources/factory", "PancakeSwap V2 Factory"),
    ("usdt_src.json", "sources/usdt", "Binance-Peg BEP20USDT"),
    ("minter_proxy_src.json", "sources/minter-proxy", "minter TransparentUpgradeableProxy shell"),
    ("rbs_proxy_src.json", "sources/rbs-proxy", "rbs TransparentUpgradeableProxy shell"),
    ("safe_proxy_src.json", "sources/rbs-safe-signer/proxy", "Safe multisig proxy wired into rbs.initialize()"),
    ("safe_singleton_src.json", "sources/rbs-safe-signer/singleton-SafeL2-1.4.1", "SafeL2 v1.4.1 singleton (masterCopy) behind the Safe proxy"),
]


def extract_one(raw_path, dest_dir, label):
    with open(raw_path) as f:
        data = json.load(f)
    result = data["result"][0]
    sc = result["SourceCode"]

    os.makedirs(dest_dir, exist_ok=True)
    file_count = 0

    s = sc.strip()
    if s.startswith("{{") and s.endswith("}}"):
        parsed = json.loads(s[1:-1])
        for relpath, entry in parsed.get("sources", {}).items():
            content = entry.get("content", "")
            # normalize the npm-remapped path into something filesystem-friendly and short
            clean = relpath.replace("npm/@openzeppelin/contracts@", "openzeppelin-contracts-")
            clean = clean.replace("project/", "")
            full = os.path.join(dest_dir, clean)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w") as out:
                out.write(content)
            file_count += 1
    elif s.startswith("{") and s.endswith("}"):
        # single-json (sources dict, no outer double-brace) - not observed here but handle defensively
        parsed = json.loads(s)
        srcs = parsed.get("sources", parsed)
        for relpath, entry in srcs.items():
            content = entry.get("content", "") if isinstance(entry, dict) else str(entry)
            full = os.path.join(dest_dir, relpath.lstrip("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w") as out:
                out.write(content)
            file_count += 1
    else:
        # legacy flattened single-file source
        name = result.get("ContractName", "Contract") + "_flattened.sol"
        full = os.path.join(dest_dir, name)
        with open(full, "w") as out:
            out.write(sc)
        file_count = 1

    meta = {
        "label": label,
        "contractName": result.get("ContractName"),
        "compilerVersion": result.get("CompilerVersion"),
        "evmVersion": result.get("EVMVersion"),
        "optimizationUsed": result.get("OptimizationUsed"),
        "runs": result.get("Runs"),
        "licenseType": result.get("LicenseType"),
        "isProxy": result.get("Proxy"),
        "implementation": result.get("Implementation"),
        "constructorArguments": result.get("ConstructorArguments"),
        "sourceFileCount": file_count,
    }
    with open(os.path.join(dest_dir, "_metadata.json"), "w") as out:
        json.dump(meta, out, indent=2)

    abi = result.get("ABI")
    if abi and abi != "Contract source code not verified":
        with open(os.path.join(dest_dir, "_abi.json"), "w") as out:
            try:
                out.write(json.dumps(json.loads(abi), indent=2))
            except Exception:
                out.write(abi)

    print(f"{label:45s} -> {dest_dir}  ({file_count} file(s), {result.get('ContractName')})")


if __name__ == "__main__":
    for raw, dest, label in TARGETS:
        extract_one(os.path.join(SCRATCH, raw), dest, label)
