# Uses uv (https://docs.astral.sh/uv) for dependency management — uv sync creates/updates .venv; run commands via uv run, no manual activation.

DATA_ROOT ?= $(HOME)/Documents/data
REPO_NAME := $(notdir $(CURDIR))
DATA_DIR  ?= $(DATA_ROOT)/$(REPO_NAME)

LAT = 10.78704710227992
LON = 106.70711329480078
TIMEZONE = Asia/Ho_Chi_Minh

GNSS_ENV = LAT=$(LAT) LON=$(LON) TIMEZONE=$(TIMEZONE)

CONSTELLATIONS_FILE = constellations.json

IDS_DIR = ids
ACTIVE_IDS_DIR = ids/active

TLES_DIR = tles

LOGS_DIR = $(DATA_DIR)/raw
FILTERED_LOGS_DIR = $(DATA_DIR)/filtered

MATCHES_FILE = $(DATA_DIR)/matched.csv
VERIFIED_FILE = $(DATA_DIR)/verified.csv

KAGGLE_FILE = kaggle/gnss.csv

.DEFAULT_GOAL := help

all: setup ids active tle log filter match verify upload stats

setup:
	@uv sync --dev

test: setup
	@uv run coverage run -m unittest discover -s tests -p 'test_*.py' -v
	@uv run coverage report

ids: setup
	@uv run python scripts/ids.py $(CONSTELLATIONS_FILE) $(IDS_DIR);

active: setup
	@uv run python scripts/active.py $(IDS_DIR) $(ACTIVE_IDS_DIR);

tle: setup
	@uv run python scripts/tle.py $(ACTIVE_IDS_DIR) $(TLES_DIR);

parquet: setup
	@uv run python scripts/parquet.py;

log: setup
	@mkdir -p $(LOGS_DIR)
	@uv run python scripts/log.py $(LOGS_DIR);

filter: setup
	@mkdir -p $(FILTERED_LOGS_DIR)
	@uv run python scripts/filter.py $(LOGS_DIR) $(FILTERED_LOGS_DIR);

match: setup filter
	@mkdir -p $(DATA_DIR)
	@$(GNSS_ENV) uv run python scripts/match.py \
	$(ACTIVE_IDS_DIR) \
	$(TLES_DIR) \
	$(FILTERED_LOGS_DIR) \
	$(MATCHES_FILE);

verify: setup match
	@mkdir -p $(DATA_DIR)
	@$(GNSS_ENV) uv run python scripts/verify.py \
	$(LOGS_DIR) \
	$(TLES_DIR) \
	$(MATCHES_FILE) \
	$(VERIFIED_FILE);

review: setup
	@uv run python scripts/review.py $(MATCHES_FILE) $(VERIFIED_FILE) $(KAGGLE_FILE);

upload: setup
	@uv run python scripts/upload.py $(MATCHES_FILE) $(KAGGLE_FILE);

stats: setup
	@$(GNSS_ENV) uv run python scripts/stats.py \
	$(KAGGLE_FILE) \
	$(TLES_DIR)

.PHONY: all run setup parquet test ids active tle log filter match verify review upload stats lock help

lock:
	uv lock

help:
	@echo "run     - full pipeline"
	@echo "setup   - uv sync --dev"
	@echo "test    - run unit tests"
	@echo "ids     - resolve constellation ids"
	@echo "active  - filter to active satellite ids"
	@echo "tle     - fetch TLEs for active ids"
	@echo "log     - fetch GNSS logs"
	@echo "filter  - filter logs"
	@echo "match   - match logs to satellites"
	@echo "verify  - verify matches"
	@echo "review  - compare matches with the published dataset"
	@echo "upload  - upload matches to Kaggle"
	@echo "stats   - print stats"
	@echo "lock    - refresh uv.lock"

# Entry point: full pipeline.
run: all
