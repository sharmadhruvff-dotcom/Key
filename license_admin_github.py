#!/usr/bin/env python3
"""GitHub-backed license manager. Fine-grained PAT needs Contents: Read and write."""
import base64, getpass, hashlib, json, os, secrets, string, requests
OWNER="sharmadhruvff-dotcom"; REPO="Key"; BRANCH="main"; FILE_PATH="keys.json"
API=f"https://api.github.com/repos/{OWNER}/{REPO}/contents/{FILE_PATH}"
BASE_HEADERS={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
def get_headers():
    token=os.environ.get("GITHUB_TOKEN") or getpass.getpass("GitHub fine-grained token (hidden): ").strip()
    if not token: raise SystemExit("GitHub token required.")
    return {**BASE_HEADERS,"Authorization":"Bearer "+token}
def read_list(h):
    r=requests.get(API,headers=h,params={"ref":BRANCH},timeout=20)
    if r.status_code==404: return {"version":1,"active_hashes":[]},None
    r.raise_for_status(); obj=r.json()
    return json.loads(base64.b64decode(obj["content"]).decode()),obj["sha"]
def write_list(h,data,sha):
    body={"message":"Update license hashes","content":base64.b64encode((json.dumps(data,indent=2)+"\n").encode()).decode(),"branch":BRANCH}
    if sha: body["sha"]=sha
    r=requests.put(API,headers=h,json=body,timeout=20); r.raise_for_status()
def digest(k): return hashlib.sha256(k.strip().encode()).hexdigest()
def make_key():
    alphabet=string.ascii_uppercase+string.digits
    return "DHRUV-"+"-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))
def main():
    print("=== sharma_dhruv_2181 | GITHUB KEY MANAGER ===")
    while True:
        print("\n1 Add key   2 Revoke key   3 Active-key count   0 Exit")
        choice=input("Select: ").strip()
        if choice=="0": return
        if choice not in ("1","2","3"): print("Invalid choice."); continue
        try:
            h=get_headers(); data,sha=read_list(h); active=data.setdefault("active_hashes",[])
            if choice=="1":
                key=make_key(); active.append(digest(key)); write_list(h,data,sha)
                print("\nNEW KEY (copy now; cannot be recovered later):",key)
                print("Added. GitHub raw-content cache may delay updates briefly.")
            elif choice=="2":
                key=getpass.getpass("Key to revoke (hidden): ").strip()
                before=len(active); active[:]=[x for x in active if x!=digest(key)]
                if len(active)==before: print("Key not found.")
                else: write_list(h,data,sha); print("Revoked. Cache may delay updates briefly.")
            else: print("Active keys:",len(active))
        except requests.HTTPError as e:
            print("GitHub API error:",e)
            if e.response is not None: print(e.response.text[:400])
        except (requests.RequestException,ValueError,KeyError) as e: print("Error:",e)
if __name__=="__main__": main()
