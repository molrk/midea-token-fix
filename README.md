# midea-token-fix

Get the **token and key** for your Midea air conditioner, so Home Assistant can control it over
your local network.

## Is this for you?

Yes, if your AC uses a Midea app (NetHome Plus, SmartHome/MSmartHome) and you see one of these:

- `Failed to get token from cloud. Code: 9999, Message: system error`
- `Code: 3102, Message: Account or password incorrect`, even though your login is right

**Why it happens**

- **9999:** the NetHome Plus cloud [stopped giving out tokens](https://github.com/mill1000/midea-msmart/issues/290).
  The SmartHome cloud still does.
- **3102:** SmartHome accounts are stored on regional servers. If you ask the wrong one, it says your
  password is wrong. This script finds the right server first.

## What you need

- The AC paired in Midea's **SmartHome** (MSmartHome) app, using an account with an **email and
  password** (not Google or Apple sign-in)
- The AC's IP address, from your router's device list
- A computer on the same network as the AC, with [uv](https://docs.astral.sh/uv/getting-started/installation/)
  or Python

## Get your token

```bash
git clone https://github.com/molrk/midea-token-fix.git
cd midea-token-fix
uvx --from msmart-ng==2026.11.1 python -I scripts/get_token_smarthome.py YOUR_AC_IP --save
```

Enter your SmartHome email and password when asked. The script checks the token against your AC,
then saves it to `secrets/<device id>.secret.json`.

<details>
<summary>Without uv (plain Python)</summary>

```bash
python3 -m venv .venv
.venv/bin/pip install msmart-ng==2026.11.1
.venv/bin/python scripts/get_token_smarthome.py YOUR_AC_IP --save
```

On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\python` instead.

</details>

> **Keep the token and key private.** Don't post them in an issue. Without `--save`, the script
> shows them on screen. Back the file up too, because you may not be able to get them again if this
> cloud also shuts down.

## Add it to Home Assistant

1. Install [Midea Smart AC](https://github.com/mill1000/midea-ac-py) from HACS and restart Home Assistant.
2. Add the integration and choose manual configuration.
3. Enter the ID, IP, port, token and key from the saved file.
4. Reserve the AC's IP address in your router so it doesn't change.

Pairing the AC to Wi-Fi again may change the token. If it stops working, run the script again.

## If it doesn't work

| Message | What to try |
|---|---|
| `No Midea device answered` | Check the IP, and that your computer is on the same network as the AC. |
| `3101` | Wrong password. Check it by signing in to the SmartHome app. |
| `3102` | That email has no SmartHome account. A NetHome Plus account doesn't count. |
| `non-English characters in the password` | Change it to one with only plain letters, numbers and symbols. |
| `3201` | Use the account the AC is paired to. Sharing the AC to another account may not work. |
| `3004` | Add `--appliance-code` with the appliance ID from your cloud account. |
| `9999` | Midea's cloud has a problem. Try again later. |
| `token didn't work` | Normal once, because the script tries two. If both fail, power-cycle the AC, wait a minute and retry. |

Still stuck? [midea-local](https://github.com/midea-lan/midea-local) is another tool that finds the
right server:

```bash
uvx --from midea-local midealocal discover --host YOUR_AC_IP --cloud-name SmartHome -u EMAIL -p PASSWORD
```

## Good to know

- Tested on one AC (a V3 device) with msmart-ng 2026.11.1. Newer versions may break the server lookup.
- Your login goes only to Midea's cloud. The script doesn't save it.
- This is unofficial and not connected to Midea.

Built on [msmart-ng](https://github.com/mill1000/midea-msmart). The server lookup comes from
[midea-local](https://github.com/midea-lan/midea-local).
