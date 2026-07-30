#!/usr/bin/env python3
"""
Quick .ai Domain Availability Checker
Usage:
    python3 check_ai_domains.py
    or
    python3 check_ai_domains.py agentbranch totmind agenthive thoughtspawn
"""

import subprocess
import sys
import re

# Add your keywords here (base names, without .ai)
KEYWORDS = [
    # Tree of Thoughts core
    "totmind", "totbranch", "totcanopy", "totgrove", "totroot", "totnode",
    "thoughttree", "mindtree", "ideatree", "decisiontree", "agenttree",
    
    # Agent interaction / spawning
    "agentspawn", "agentbranch", "agentfork", "agentweave", "agentloom",
    "subagentspawn", "multiagentspawn", "agenthive", "agentswarm", "agentmesh",
    "thoughtspawn", "mindspawn", "ideaspawn", "decisionspawn",
    
    # Orchestration / coordination
    "agentorchestrate", "thoughtorchestrate", "mindorchestrate",
    "agentorchestra", "thoughtorchestra", "agentconductor",
    "agentdelegate", "thoughtdelegate", "agentcoordinate",
    
    # Tree metaphors
    "agentcanopy", "thoughtcanopy", "mindcanopy", "agentgrove", "thoughtgrove",
    "agentroot", "thoughtroot", "mindroot", "agentbranch", "thoughtbranch",
    "agentleaf", "thoughtleaf", "agentforest", "thoughtforest",
    
    # General agentic / ToT vibes
    "agenticmind", "agenticthought", "agenticbranch", "agenticspawn",
    "totagent", "agenttot", "treethoughts", "thoughtsai",
    "agentflow", "thoughtflow", "mindflow", "agentloop", "thoughtloop",
    
    # More creative ones
    "agentnest", "thoughtnest", "mindnest",
    "agentlattice", "thoughtlattice",
    "agenttapestry", "thoughttapestry",
    "agentconstellation", "thoughtconstellation",
]

def check_domain(base: str) -> str:
    domain = f"{base}.ai"
    try:
        result = subprocess.run(
            ["whois", domain],
            capture_output=True,
            text=True,
            timeout=15
        )
        output = result.stdout.lower()

        # .ai registry usually returns "Domain not found" or similar when available
        if "domain not found" in output or "not found" in output or "status: available" in output:
            return "AVAILABLE"
        elif "status: registered" in output or "registrar:" in output:
            return "TAKEN"
        else:
            return "UNKNOWN"
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    except FileNotFoundError:
        return "WHOIS_NOT_INSTALLED"
    except Exception as e:
        return f"ERROR: {e}"

def main():
    bases = KEYWORDS.copy()

    # Allow passing extra bases via command line
    if len(sys.argv) > 1:
        bases.extend(sys.argv[1:])

    print("Checking .ai domains...\n")
    print(f"{'Domain':<35} {'Status'}")
    print("-" * 50)

    for base in sorted(set(bases)):
        status = check_domain(base)
        domain = f"{base}.ai"
        print(f"{domain:<35} {status}")

    print("\nNote: Results are not 100% guaranteed. Always double-check on a registrar.")
    print("If 'WHOIS_NOT_INSTALLED' appears, run: sudo apt install whois")

if __name__ == "__main__":
    main()