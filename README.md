# orphan-index

Good code dies when one person gets a new job. The idea was fine. The timing was wrong.

Scans GitHub for abandoned repositories with >50 stars. Analyzes why they died — maintainer burnout, dependency rot, superseded, funding loss. Shows which orphaned code deserves a second chance.

## Install

```bash
pip install -e .
```

## Usage

```bash
# Scan a topic for abandoned repos
python -m orphan_index scan "mesh networking" --min-stars 50 --dormant 365

# Scan by language
python -m orphan_index scan rust --language --min-stars 100

# Search local index
python -m orphan_index search "embedded"

# List by death cause
python -m orphan_index list --cause maintainer-burnout
python -m orphan_index list --rescue high

# Statistics
python -m orphan_index stats
```

## Output

```
  *** alice/mesh-toolkit                       200★    500d  lost-interest        Rust
  **  bob/quantum-sim                          150★    730d  maintainer-burnout   Python
  *   carol/old-raytracer                       75★   1200d  superseded           C
```

Stars indicate rescue potential. `***` = high, `**` = medium, `*` = low.

## Death Causes

`maintainer-burnout` — too many issues, not enough hands. `superseded` — a better version exists. `lost-interest` — quiet fade. `abandoned` — 5+ years dark. `archived` — owner locked it.

## Why

Great ideas die because one person got a new job, not because the idea was wrong. This is the rescue shelter.

## License

MIT
