"""Regression tests for the separately published WiFiPool. Never contact the network."""
from types import SimpleNamespace
from unittest.mock import patch
import subprocess

import yaml

import direct


def test_wifi_requires_exact_status_and_clean_exit():
    for rc, status, expected in [(0, '204', True), (0, '200', False),
                                 (0, '302', False), (28, '204', False)]:
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], rc, status)) as run:
            assert direct._wifi_head(20001) is expected
            args = run.call_args.args[0]
            assert '127.0.0.1:20001' in args and '-I' in args and '-k' not in args
            assert args[-1] == 'https://www.gstatic.com/generate_204'
    with patch.object(subprocess, 'run', side_effect=subprocess.TimeoutExpired('curl', 6)):
        assert not direct._wifi_head(20001)


def test_wifi_rechecks_without_relaxing_certificate_validation():
    proxy = dict(type='http', server='example.org', port=443, tls=True)
    cfg = direct.build_mihomo_config([{'proxy': proxy}])
    assert cfg['proxies'][0]['skip-cert-verify'] is False
    assert 'skip-cert-verify' not in proxy


def test_wifi_keeps_only_verified_candidates_and_the_local_favorite(tmp_path):
    cfg = SimpleNamespace(secret_key='demo', max_total_nodes=20, public_dir=str(tmp_path))
    saved = dict(type='http', name='saved', server='a.example.org', port=443, tls=True)
    fail = dict(saved, name='fail', server='b.example.org')
    passed = dict(saved, name='pass', server='c.example.org')
    with patch.object(direct, '_wifi_candidates', return_value=[fail, passed, saved]), \
         patch.object(direct, '_wifi_favorite', return_value=saved), \
         patch.object(direct, '_wifi_recheck', return_value=[passed]) as check:
        direct._write_wifi_provider(cfg, [], 'mihomo')
        check.assert_called_once_with('mihomo', [saved, fail, passed])
    result = yaml.safe_load((tmp_path / 'demo' / 'nodes-wifi.yaml').read_text(encoding='utf-8'))
    assert result['proxies'] == [saved, passed]
    assert not (tmp_path / 'nodes-wifi.yaml').exists()
