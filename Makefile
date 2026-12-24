SYSTEM_PYTHON ?= /usr/bin/python3
BUILD_PYTHON ?= 3.13
BUILD = uv run --python $(BUILD_PYTHON) python -m hoard.build
STAGED = dist/staged

.PHONY: test test-system build window check check-window link doctor ci video

test:
	uv run pytest

test-system:
	uv run --isolated --python $(SYSTEM_PYTHON) pytest

build:
	$(BUILD)

window:
	uv run --python $(BUILD_PYTHON) python workflow/assemble.py

check-window:
	rm -rf $(STAGED) && uv run --python $(BUILD_PYTHON) python workflow/assemble.py . $(STAGED)
	python3 workflow/checker/check_ui.py $(STAGED)

check:
	$(BUILD) --check

link:
	$(BUILD) --link

doctor:
	cd "$$($(BUILD) --link)" && $(SYSTEM_PYTHON) hoard.py doctor

ci:
	rm -rf .ci-clone
	git clone --quiet . .ci-clone
	cd .ci-clone && uv sync --quiet && uv run pytest -q && $(BUILD) --check && $(MAKE) check-window
	rm -rf .ci-clone

# films demos/*.demo against the real Alfred, one video beside each scenario; ONLY=03 films those starting with 03,
# KEYWORD=kob opens the window with kob where the keyword was changed in Alfred
video:
	KOBOLD_KEYWORD=$(KEYWORD) uv run python workflow/video.py demos $(ONLY)
