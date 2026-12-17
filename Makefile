PYTHON ?= python3
VENV := $(CURDIR)/.venv
export PATH := $(VENV)/bin:$(PATH)

.PHONY: setup verify inventory ping deploy bootstrap check tailscale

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
