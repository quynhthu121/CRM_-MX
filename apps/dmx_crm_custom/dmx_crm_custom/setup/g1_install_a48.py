"""G1: cài lại Server Script A4.8 (dmx_wp_lead, dmx_woo_order) từ /workspace/scripts/setup_a48.py (idempotent).
Chạy:  bench --site dmx.localhost execute dmx_crm_custom.setup.g1_install_a48.run
"""
import runpy


def run():
	ns = runpy.run_path("/workspace/scripts/setup_a48.py")
	ns["run_setup"]()
