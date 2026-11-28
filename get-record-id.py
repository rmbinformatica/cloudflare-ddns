import requests
from getpass import getpass

zone_id = input("Zone ID: ").strip()
host = input("Nome DNS completo: ").strip()
kind = input("Tipo (A ou AAAA): ").strip().upper()
token = getpass("API Token: ")

response = requests.get(
    f"https://api.cloudflare.com/client/v4/zones/{zone_id}/dns_records",
    headers={"Authorization": f"Bearer {token}"},
    params={"name.exact": host, "type": kind},
    timeout=10,
)

response.raise_for_status()
data = response.json()
print("Sucesso:", data["success"])
print([(r["id"], r["type"], r["name"], r["content"]) for r in (data.get("result") or [])])
del token
exit()