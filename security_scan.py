#!/usr/bin/env python3
"""
Security Scan Script for Open Data Explorer.
Performs static analysis checks on env variables, gitignore config,
and regex checks for hardcoded credentials or missing HTTP timeouts.
"""
import os
import re
import sys

try:
    from colorama import Fore, Style, init
    init(autoreset=True)
except ImportError:
    # Fallback to standard ANSI colors if colorama is not installed
    class Fore:
        RED = "\033[31m"
        GREEN = "\033[32m"
        YELLOW = "\033[33m"
        BLUE = "\033[34m"
        RESET = "\033[39m"
    class Style:
        BRIGHT = "\033[1m"
        RESET_ALL = "\033[0m"

# Basic credentials signature pattern
KEY_REGEX = re.compile(
    r'(?i)\b(api_key|apikey|secret_key|private_key|auth_token|token|password)\b\s*=\s*["\']([^"\']{8,})["\']'
)

# HTTP client request call pattern
HTTP_CALL_REGEX = re.compile(
    r'\b(httpx|requests)\.(get|post|put|delete|patch|request|Client)\('
)

def print_result(check_name: str, passed: bool, message: str = ""):
    """Helper to log colored check outcome."""
    status = f"{Fore.GREEN}[PASS]" if passed else f"{Fore.RED}[FAIL]"
    msg = f" - {message}" if message else ""
    print(f"{Style.BRIGHT}{check_name:<40} {status}{msg}")

def check_env_file() -> bool:
    """Verifies that .env exists and is mentioned in .gitignore."""
    env_exists = os.path.exists(".env")
    if not env_exists:
        print_result("Check .env exists", False, ".env file not found in root.")
        return False
        
    gitignore_exists = os.path.exists(".gitignore")
    if not gitignore_exists:
        print_result("Check .env gitignored", False, ".gitignore file not found.")
        return False
        
    with open(".gitignore", "r") as f:
        gitignore_content = f.read()
        
    ignored = ".env" in gitignore_content
    print_result("Check .env gitignored", ignored, ".env entry missing from .gitignore" if not ignored else "")
    return ignored

def check_gitignore_coverage() -> bool:
    """Verifies that gitignore covers .env, venv, and __pycache__."""
    if not os.path.exists(".gitignore"):
        print_result("Check .gitignore coverage", False, ".gitignore file not found.")
        return False
        
    with open(".gitignore", "r") as f:
        content = f.read()
        
    missing = []
    for item in [".env", "venv", "__pycache__"]:
        if item not in content:
            missing.append(item)
            
    passed = len(missing) == 0
    msg = f"Missing items: {', '.join(missing)}" if not passed else "Covers .env, venv, and __pycache__"
    print_result("Check .gitignore coverage", passed, msg)
    return passed

def scan_files() -> bool:
    """Scans all Python files for hardcoded key patterns and missing timeouts."""
    hardcoded_keys_found = False
    missing_timeouts_found = False
    
    python_files = []
    for root, _, files in os.walk("."):
        # Exclude environment paths
        if any(p in root for p in ["venv", ".venv", ".git", "__pycache__"]):
            continue
        for file in files:
            if file.endswith(".py") and file != "security_scan.py":
                python_files.append(os.path.join(root, file))
                
    for filepath in python_files:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            
        for idx, line in enumerate(lines, 1):
            # 1. Check for hardcoded API keys
            match = KEY_REGEX.search(line)
            if match:
                # Exclude dummy examples or environment reads
                key_name, val = match.groups()
                if "env" not in val.lower() and "placeholder" not in val.lower() and not val.startswith("${"):
                    print(f"{Fore.YELLOW}  - Hardcoded credential key candidate in {filepath}:{idx} -> {key_name}")
                    hardcoded_keys_found = True
                    
            # 2. Check for missing timeouts in HTTP requests
            if HTTP_CALL_REGEX.search(line) and "timeout=" not in line and "Client(" not in line:
                # Check surrounding context (e.g. multi-line request)
                multiline_code = "".join(lines[idx-1:idx+3])
                if "timeout=" not in multiline_code:
                    print(f"{Fore.YELLOW}  - Missing timeout in request call at {filepath}:{idx}")
                    missing_timeouts_found = True
                    
    print_result("Scan python files for hardcoded keys", not hardcoded_keys_found)
    print_result("Scan python files for missing timeouts", not missing_timeouts_found)
    
    return not (hardcoded_keys_found or missing_timeouts_found)

def main():
    print(f"\n{Style.BRIGHT}{Fore.BLUE}=== Running Open Data Explorer Security Verification ===\n")
    
    env_ok = check_env_file()
    gitignore_ok = check_gitignore_coverage()
    scan_ok = scan_files()
    
    print("\n" + "="*50)
    if env_ok and gitignore_ok and scan_ok:
        print(f"{Style.BRIGHT}{Fore.GREEN}ALL SECURITY CHECKS PASSED SUCCESSFULLY!{Style.RESET_ALL}")
        sys.exit(0)
    else:
        print(f"{Style.BRIGHT}{Fore.RED}SECURITY VERIFICATION FAILED. Review issues listed above.{Style.RESET_ALL}")
        sys.exit(1)

if __name__ == "__main__":
    main()
