# flashforge-core

The shared client code behind [flashforge-web-monitor](https://github.com/KennethDale/flashforge-web-monitor) and
[flashforge-orca-plugin](https://github.com/KennethDale/flashforge-orca-plugin), for the FlashForge Adventurer 5M.
It has one dependency, `httpx`.

| Module | What it does |
|---|---|
| `flashforge_core.printer` | Async client for the printer's TCP (8899) and HTTP (8898) interfaces, and the camera URL |
| `flashforge_core.monitor` | Polls the printer, tracks print phases and temperature history, and emits events |
| `flashforge_core.store` | SQLite history of finished prints |
| `flashforge_core.discovery` | Finds printers on the LAN with a UDP broadcast |
| `flashforge_core.simulator` | A simulated printer that speaks the same protocols, for tests and demos |

The wire protocol is documented in [docs/protocol.md](docs/protocol.md).

## Install

```sh
pip install "flashforge-core @ git+https://github.com/KennethDale/flashforge-core.git@main"
```

## Development

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
ruff check . && ruff format --check . && pyright && pytest
```

Tests run against the simulator, so no printer is needed. If you add protocol behaviour, teach the simulator
about it and test against that.

The two projects that use this track `main`, so a change here reaches them the next time they reinstall
(`pip install --upgrade --force-reinstall flashforge-core`, or rebuild the Docker image / plugin). Keep `main`
working: CI runs on every push. Version tags (`v0.2.0`) mark notable states but nothing pins them.

MIT licensed.
