PYTHON ?= python3
VENV := $(CURDIR)/.venv
export PATH := $(VENV)/bin:$(PATH)

.PHONY: setup verify inventory ping deploy bootstrap check tailscale hermes-prepare hermes

setup:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/python -m pip install -r requirements.txt
	ansible-galaxy collection install -r collections/requirements.yml -p .ansible/collections --no-deps

verify:
	ansible --version
	ansible-navigator --version
	ansible-playbook -i inventories/local.yml --syntax-check playbooks/smoke.yml
	ansible-playbook -i inventories/local.yml playbooks/smoke.yml
	ansible-playbook --syntax-check playbooks/site.yml
	$(VENV)/bin/python -m unittest discover -s tests -v

inventory:
	ansible-inventory --graph

ping:
	ansible k3s_cluster -m ansible.builtin.ping

deploy:
	ansible-navigator run playbooks/site.yml

bootstrap:
	ansible-playbook playbooks/argocd.yml

tailscale:
	ansible-playbook playbooks/tailscale.yml

check:
	ansible-playbook playbooks/site.yml --check

hermes-prepare:
	ansible-playbook playbooks/hermes-prepare.yml

hermes:
	ansible-playbook playbooks/hermes.yml

.PHONY: new-app plan-app check-app verify-app
new-app plan-app check-app verify-app: export name := $(value name)
new-app plan-app check-app verify-app: export port := $(value port)
new-app plan-app check-app verify-app: export path := $(value path)
new-app plan-app check-app verify-app:
	$(VENV)/bin/python scripts/new_app.py $@
