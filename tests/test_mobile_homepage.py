"""Approved mobile preview becomes production homepage without altering frozen strategy."""
from pathlib import Path
import re
from hashlib import sha256
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def test_full_app_preserves_strategy_storage_and_entry_point():
    source=(ROOT/"index.html").read_text(encoding="utf-8")
    frozen_sections = [
        ('function liveBuyState(', 'function renderLivePanel(',
         'b4981678d79f87c3e8a125c264c5ee9a343d4daf38ccc11f8a7f7c566a071d33'),
        ('function valMA(', 'function graph(',
         '3ab834d1c31fb8ec7cf331a4825de7ab78880d639aa8b90ed4c38731a342f548'),
        ('function btOne(', "$$('[data-tab]').forEach(b=>b.addEventListener",
         '1e8db117487f7c14e58ff5dd12638a62ebfbb6588f53403d14cfcffce0f00386'),
    ]
    for start, end, expected in frozen_sections:
        begin=source.index(start)
        section=source[begin:source.index(end,begin)]
        assert sha256(section.encode()).hexdigest()==expected
    assert "const STORE='ashare_personal_v12_'" in source
    src=(ROOT/"scripts/build_site.py").read_text(encoding="utf-8")
    assert "shutil.copy2(BASE/'index.html', site/'app.html')" in src
    assert "shutil.copy2(BASE/'mobile.html', site/'index.html')" in src
    assert "build_v2_study.js" in src
    assert "build_entry_quality_v22.js" in src
    assert "build_matched_control.js" in src


def test_mobile_homepage_is_data_driven_and_links_original_features():
    html=(ROOT/"mobile.html").read_text(encoding="utf-8")
    assert "手机首页" in html
    assert "原策略不变" in html
    assert "不允许启用候选规则" in html
    assert 'href="./app.html"' in html
    assert "./data/screen.json" in html
    assert "./data/evidence_control.json" in html
    assert "./data/backtest_v2.json" in html
    assert "tracker/index.json" not in html or "signal_tracker.json" not in html
    assert "ref=signal-evidence-ledger" in html
    assert "不构成独立前瞻验证" in html
    assert "按股票聚类" in html
    assert "评分仅排序用" in html
    assert "不能补写" in html
    assert "const stocks=[" not in html
    assert "let stocks=[]" in html
    assert "loadLatestResearch()" in html
    assert 'id="signalCount"' in html
    assert 'id="coveredCount"' in html
    assert 'id="controlDifference"' in html
    assert 'id="ledgerStatus"' in html
    assert 'id="historyEligible"' in html
    assert 'id="searchStock"' in html
    assert "价格门槛" in html
    assert 'name="viewport"' in html


def test_mobile_javascript_syntax_and_render_element_references(tmp_path):
    html=(ROOT/"mobile.html").read_text(encoding="utf-8")
    scripts=re.findall(r'<script(?:\s[^>]*)?>(.*?)</script>',html,re.S)
    assert len(scripts)==1
    js=tmp_path/"mobile.js"
    js.write_text("\n".join(scripts),encoding="utf-8")
    p=subprocess.run(["node","--check",str(js)],text=True,capture_output=True,timeout=15)
    assert p.returncode==0,p.stdout+"\n"+p.stderr
    for key in ["signalCount","coveredCount","eligibleCount","coverageText",
                "screenDateLine","lastScreenDate","controlPairs","signalAvg","controlAvg",
                "controlDifference","controlClusterBounds","controlClusterLabel",
                "historyEligible","masterCount","missingHist","currentST",
                "ledgerStatus","ledgerDescription","sealedDates","mobileStatus"]:
        assert f'id="{key}"' in html,key
