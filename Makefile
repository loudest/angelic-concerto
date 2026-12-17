.PHONY: build-engine build-engine-rust build-engine-go build-engine-cpp build-engine-all setup-samples install test test-rust test-go demo-score demo-ff200 demo-agent demo-sheet clean

PYTHON ?= python3

build-engine:
	bash engine/build_engine.sh --backend auto

build-engine-rust:
	bash engine/build_engine.sh --backend rust

build-engine-go:
	bash engine/build_engine.sh --backend go

build-engine-cpp:
	bash engine/build_engine.sh --backend cpp

build-engine-all:
	bash engine/build_engine.sh --backend all

setup-samples:
	bash scripts/setup_samples.sh

install: build-engine
	$(PYTHON) -m pip install -e .

test: build-engine
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

test-rust: build-engine-rust
	cargo test --manifest-path engine/rust/Cargo.toml

test-go: build-engine-go
	cd engine/go && go test -v ./...

demo-score:
	PYTHONPATH=src $(PYTHON) -m angelic_concerto.cli compose --preset chronicles_of_the_mana_tree --out output/chronicles_score.json

demo-ff200:
	PYTHONPATH=src $(PYTHON) -m angelic_concerto.cli compose --preset aeterna_fantasia_ff200 --out output/aeterna_fantasia_score.json

demo-agent:
	PYTHONPATH=src $(PYTHON) -m angelic_concerto.cli agent "5-minute nostalgic Chrono Trigger snow village symphony" --provider local --plan-only --out-dir output/maestro_demo

demo-sheet: demo-score
	MPLCONFIGDIR=/tmp/mpl PYTHONPATH=src $(PYTHON) -m angelic_concerto.cli sheet --score output/chronicles_score.json --out-dir output/sheet_music --formats musicxml mxl pdf mid --layout full --pdf-layout condensed --preview-png

clean:
	rm -rf engine/*.dylib engine/*.so engine/rust/target engine/go/*.dylib engine/go/*.so engine/go/*.h src/angelic_concerto/_native/*.dylib src/angelic_concerto/_native/*.so src/angelic_concerto/_native/*.h output/ build/ dist/ *.egg-info
