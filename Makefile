#!make
DRY_RUN_OPTION := $(if $(DRY_RUN),--dry-run)

# If the first argument is "docs" treat additional "targets" as parameters
ifeq (docs,$(firstword $(MAKECMDGOALS)))
  DOCS_LANGUAGE := $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))
  ifndef DOCS_LANGUAGE
    DOCS_LANGUAGE := en
  endif
  # turn the parameters into do-nothing targets
  $(eval $(RUN_ARGS):;@:)
endif

.HELP: version ## Show the current version
version:
	@python -c "from goodreads_export.version import VERSION; print(VERSION)"

.HELP: ver-bug ## Tag the current commit as the next bug release, DRY_RUN=1 only previews
ver-bug:
	python scripts/release.py bug $(DRY_RUN_OPTION)

.HELP: ver-feature ## Tag the current commit as the next feature release, DRY_RUN=1 only previews
ver-feature:
	python scripts/release.py feature $(DRY_RUN_OPTION)

.HELP: ver-release ## Tag the current commit as the next major release, DRY_RUN=1 only previews
ver-release:
	python scripts/release.py release $(DRY_RUN_OPTION)

.HELP: reqs  ## Upgrade requirements including pre-commit
reqs:
	pre-commit autoupdate
	uv lock --upgrade
	uv sync --frozen --python .venv

.HELP: refresh ## Refresh test resources
refresh:
	bash ./scripts/refresh_test_resources.sh

.PHONY: docs # mark as phony so it always runs even we have a docs folder
.HELP: docs  ## Docs preview for the language specified (bg de en es fr ru), like "make docs ru", by default build for English
docs:
	@LANG="$(if $(DOCS_LANGUAGE),$(DOCS_LANGUAGE),en)"; \
	bash ./scripts/build-docs.sh --copy-assets "$$LANG"; \
	(sleep 2 && open -a "Google Chrome" http://127.0.0.1:8000/) & \
	mkdocs serve -f docs/_mkdocs.yml


.HELP: help  ## Display this message
help:
	@grep -E \
		'^.HELP: .*?## .*$$' $(MAKEFILE_LIST) | \
		sort | \
		awk 'BEGIN {FS = ".HELP: |## "}; {printf "\033[36m%-19s\033[0m %s\n", $$2, $$3}'
