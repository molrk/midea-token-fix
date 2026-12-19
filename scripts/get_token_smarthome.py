#!/usr/bin/env python3
"""Fetch the V3 token/key for a Midea-based AC from the SmartHome cloud.

msmart-ng's discovery asks the NetHome Plus cloud for tokens, and that
cloud's getToken now fails with error 9999 (midea-msmart issue #290).
The SmartHome (MSmartHome) cloud still issues tokens, so this script asks
it directly. Accounts live on regional servers, which msmart-ng doesn't look
up, so this script does that first. Each token is checked against the device
before it is shown.

Requirements:
  * msmart-ng (tested against 2026.11.1; uvx fetches it for you)
  * The AC paired in the *SmartHome* app, using an email account created in
    that app.

Usage:
  uvx --from msmart-ng==2026.11.1 python -I scripts/get_token_smarthome.py <AC_IP> --save

The account and password are read from MIDEA_ACCOUNT / MIDEA_PASSWORD, or
asked for, so they never end up in your shell history.
"""
import argparse
import asyncio
import getpass
import json
import os
import sys
from pathlib import Path

try:
    from msmart.cloud import ApiError, CloudError, SmartHomeCloud
    from msmart.discover import Discover
    from msmart.lan import AuthenticationError, Security
except ImportError:
    sys.exit("msmart-ng not found. Run this with the Python from msmart-ng's venv.")

HINTS = {
    "3102": "Wrong email or password, or the email isn't registered in the SmartHome app.",
    "3201": "This account doesn't own the device. Use the account the AC is paired to, or pass --appliance-code.",
    "3004": "Cloud rejected the request. Try --appliance-code with the ID shown in the SmartHome app.",
    "9999": "Cloud system error. Retry later.",
}


async def use_account_server(cloud: SmartHomeCloud, account: str) -> None:
    """Point the cloud client at the regional server that holds the account."""
    # The default server answers 3102 "password incorrect" for accounts held elsewhere.
    body = cloud._build_request_body({
        "platformId": "1",
        "clientType": 8,
        "clientSrc": 8,
        "userType": "0",
        "userName": cloud._security.encrypt_aes_app_key(account.encode()).hex(),
    })
    # shortcut: uses msmart-ng private methods, drop this once msmart-ng looks up the server itself
    route = await cloud._api_request("/v1/unitcenter/router/user/name", body)
    url = (route or {}).get("masUrl")
    if url:
        cloud._base_url = url.split("/mas/")[0]


async def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("host", help="IP address of the AC")
    p.add_argument("--appliance-code", type=int,
                   help="Appliance ID from the cloud account, if it differs from the LAN ID")
    p.add_argument("--save", action="store_true",
                   help="Write the result to secrets/<id>.secret.json (chmod 600)")
    args = p.parse_args()

    dev = await Discover.discover_single(args.host, auto_connect=False)
    if dev is None:
        print(f"No Midea device answered at {args.host}.", file=sys.stderr)
        return 1
    print(f"Found device id={dev.id} type={dev.type!r} version={dev.version}")
    if dev.version != 3:
        print("This isn't a V3 device, so it needs no token. Add it to HA with just its ID, IP and port.")
        return 0

    account = os.getenv("MIDEA_ACCOUNT") or input("SmartHome account email: ")
    password = os.getenv("MIDEA_PASSWORD") or getpass.getpass("SmartHome password: ")

    cloud = SmartHomeCloud(account=account, password=password)
    try:
        await use_account_server(cloud, account)
    except CloudError as e:
        print(f"Server lookup failed, using the default server: {e}", file=sys.stderr)
    print(f"Using server {cloud._base_url}")
    try:
        await cloud.login()
    except CloudError as e:
        print(f"Login failed: {e}", file=sys.stderr)
        hint = HINTS.get(str(getattr(e, "code", None)))
        if hint:
            print(f"  -> {hint}", file=sys.stderr)
        return 1

    code = args.appliance_code or dev.id
    for i, endian in enumerate(("little", "big")):
        udpid = Security.udpid(dev.id.to_bytes(6, endian)).hex()
        try:
            token, key = await cloud.get_token(udpid, code)
        except ApiError as e:
            print(f"getToken ({endian}) failed: {e}", file=sys.stderr)
            hint = HINTS.get(str(e.code))
            if hint:
                print(f"  -> {hint}", file=sys.stderr)
            continue
        except CloudError as e:
            print(f"getToken ({endian}) failed: {e}", file=sys.stderr)
            continue

        try:
            await dev.authenticate(token, key)
        except AuthenticationError:
            print(f"The {endian}-endian token was rejected by the device.", file=sys.stderr)
            if i == 0:
                # Modules briefly refuse new handshakes after a failed one.
                await asyncio.sleep(10)
            continue

        result = {"id": dev.id, "ip": dev.ip, "port": dev.port, "token": token, "key": key}
        print(json.dumps(result, indent=2))
        if args.save:
            out = Path(__file__).resolve().parent.parent / "secrets" / f"{dev.id}.secret.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(result, indent=2))
            out.chmod(0o600)
            print(f"Saved to {out}")
        print("Back this up somewhere safe: it keeps working even if the cloud goes away.")
        return 0

    print("No working token. If you just got rejected, power-cycle the AC and wait 1 minute "
          "before retrying. Then try the other routes in README.md.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
