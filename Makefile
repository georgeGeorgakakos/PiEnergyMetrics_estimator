.PHONY: install install-dev test info watch calibrate

install:          ## install the pipower CLI for the current user (needs pipx)
	pipx install .

install-dev:      ## editable install with test dependencies
	pip install -e '.[dev,mqtt]'

test:             ## run the test suite (no Raspberry Pi needed)
	python3 -m pytest -q

info:             ## on the Pi: what can this board measure?
	python3 -m pipower info

watch:            ## on the Pi: live readings
	python3 -m pipower watch

calibrate:        ## on the Pi: measure V_max (and P_idle/P_max on Pi 5)
	python3 -m pipower calibrate
