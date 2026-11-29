"""Lock startup surfaces to the single brand token across build outputs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_all_startup_surfaces_use_generated_brand_and_fade():
    brand = json.loads((ROOT / 'ui_design/tokens.json').read_text(encoding='utf-8'))['brand']
    main = (ROOT / 'desktop_qt/qml/Main.qml').read_text(encoding='utf-8')
    cover = (ROOT / 'desktop_qt/qml/StartupCover.qml').read_text(encoding='utf-8')
    assert 'color: startup.revealing ?' in main and 'StartupCover {' in main
    assert 'color: Theme.iconBackground' in cover and 'NumberAnimation {' in cover
    assert 'Theme.motionReduced' in cover
    css = (ROOT / 'ui/public/startup.generated.css').read_text(encoding='utf-8')
    assert f'--icon-background: {brand["iconBackground"]}' in css
    assert 'transition: opacity var(--startup-fade)' in css
    for page in (ROOT / 'ui/index.html', ROOT / 'shell/loading/index.html'):
        text = page.read_text(encoding='utf-8')
        assert './startup.generated.css' in text and 'id="startup"' in text
    assert (ROOT / 'shell/loading/startup.generated.css').read_text(encoding='utf-8') == css
    config = json.loads((ROOT / 'shell/src-tauri/tauri.conf.json').read_text(encoding='utf-8'))
    assert config['app']['windows'][0]['backgroundColor'] == brand['iconBackground']
    from abook.webui import remote_studio
    assert '/startup.generated.css' in remote_studio.PUBLIC_STATIC
