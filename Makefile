.PHONY: build-engine setup-samples install test demo-score clean

PYTHON ?= python3

build-engine:
	bash engine/build_engine.sh

setup-samples:
	bash scripts/setup_samples.sh

install: build-engine
	$(PYTHON) -m pip install -e .

test: build-engine
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

demo-score:
	PYTHONPATH=src $(PYTHON) -m angelic_concerto.cli compose --preset chronicles_of_the_mana_tree --out output/chronicles_score.json

clean:
	rm -rf engine/*.dylib engine/*.so src/angelic_concerto/_native/*.dylib src/angelic_concerto/_native/*.so output/ build/ dist/ *.egg-info
