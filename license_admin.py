#!/usr/bin/env python3
"""Remote license manager CLI."""
import os, getpass, requests, sys

BASE_URL=os.environ.get("LICENSE_API_URL","https://YOUR-DOMAIN.example").rstrip("/")
TIMEOUT=15

def admin_headers():
    token=os.environ.get("LICENSE_ADMIN_TOKEN") or getpass.getpass("Admin token: ")
    return {"Authorization":"Bearer "+token,"Content-Type":"application/json"}

def call(method,path,**kwargs):
    try:
        r=requests.request(method,BASE_URL+path,headers=admin_headers(),timeout=TIMEOUT,**kwargs)
        data=r.json()
    except requests.RequestException as e:
        print("Network error:",e); return
    except ValueError:
        print("Server returned a non-JSON response."); return
    if not r.ok:
        print("Error:",data.get("error") or data.get("message") or r.status_code); return
    if path.endswith("/create"):
        print("\\nNEW LICENSE KEY:",data["key"])
        print("Expiry:",data["expires_at"] or "Never")
        print("Save this key now; the server stores only its hash.")
    else:
        print(data)

def main():
    if "YOUR-DOMAIN" in BASE_URL:
        print("Set LICENSE_API_URL to your deployed HTTPS server URL first."); return
    while True:
        print("\\n=== sharma_dhruv_2181 | LICENSE MANAGER ===")
        print("1. Create key   2. Revoke key   3. List licenses   0. Exit")
        choice=input("Select: ").strip()
        if choice=="1":
            try: days=int(input("Validity in days (0 = lifetime): ").strip())
            except ValueError: print("Enter a number."); continue
            note=input("Note (optional): ").strip()
            call("POST","/v1/admin/create",json={"days":days,"note":note})
        elif choice=="2":
            key=getpass.getpass("Key to revoke (hidden): ").strip()
            call("POST","/v1/admin/revoke",json={"key":key})
        elif choice=="3":
            call("GET","/v1/admin/list")
        elif choice=="0": break
        else: print("Invalid option.")
if __name__=="__main__": main()
