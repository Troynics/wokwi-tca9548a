.PHONY: generate check

generate:  ## Regenerate chip.json and wokwi-chip.svg from the shared config
	python3 scripts/generate.py

check:  ## Verify generated files are up to date (CI-friendly)
	python3 scripts/generate.py --check
