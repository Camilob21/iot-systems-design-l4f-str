.PHONY: help doctor validate test build flash

help:
	@printf '%s\n' 'make doctor          Inventario local' \
		'make validate        Sintaxis de shell' \
		'make test            Contratos Python con pytest' \
		'make build ARGS=...  Plan con scripts/build.sh' \
		'make flash ARGS=...  Plan con scripts/flash.sh'

doctor:
	bash scripts/doctor.sh

validate:
	bash -n scripts/build.sh
	bash -n scripts/flash.sh
	bash -n scripts/doctor.sh
	bash -n scripts/setup_host.sh

test:
	PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=host/src python -B -m pytest -p no:cacheprovider tests

build:
	bash scripts/build.sh $(ARGS)

flash:
	bash scripts/flash.sh $(ARGS)
