# Trading Strategy systemd User Service

User-level systemd service that runs the statistical arbitrage strategy
(`quant/strategy.py`) in continuous mode. No root required.

Unit file: `~/.config/systemd/user/trading-strategy.service`

## Continuous mode

The service runs `strategy.py` with no `--once` flag. In this mode the script
loops every 5 minutes and exits on its own at 14:00 MDT (market close).

## Start / stop

```bash
# Start now (does not survive reboot unless enabled)
systemctl --user start trading-strategy

# Stop a running instance
systemctl --user stop trading-strategy

# Check current status
systemctl --user status trading-strategy
```

## Enable / disable (start automatically)

```bash
# Start automatically at login / boot (requires lingering for boot-time start:
#   sudo loginctl enable-linger $USER )
systemctl --user enable trading-strategy

# Stop starting automatically
systemctl --user disable trading-strategy
```

## Follow logs

```bash
# Live tail
journalctl --user -u trading-strategy -f

# Today's logs
journalctl --user -u trading-strategy --since today
```

## Restart behavior

- `Restart=on-failure` with `RestartSec=60`.
- If the script **crashes** (non-zero exit), systemd waits 60 seconds and
  restarts it.
- When the script **exits cleanly** at market close (exit code 0), systemd does
  NOT restart it. The service simply goes inactive until you start it again
  (or until the next login/boot if enabled).

## After editing the unit file

```bash
systemctl --user daemon-reload
```

## Environment

- `EnvironmentFile=/opt/data/agentic-os-root/workspace/trading/.env` supplies
  `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`.
- `TZ=America/Edmonton` so the 14:00 MDT market-close logic works correctly.
- Python interpreter: `/opt/hermes/.venv/bin/python3` (project virtualenv).
