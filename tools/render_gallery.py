"""Render the public Gallery from the catalog-owned public manifest."""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

from localization import LOCALES
import place_examples

SITE = "https://enterlocus.com"
APP_STORE = "https://apps.apple.com/app/id6802168265"
DEFAULT_WEB_PLACES_PATH = Path(__file__).resolve().parents[1] / "data" / "web-places.json"


def load_web_places(path: Path = DEFAULT_WEB_PLACES_PATH) -> dict:
    if not path.is_file():
        return {"baseUrl": "https://web.enterlocus.com/", "places": {}, "scenes": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def web_url_for(web_places: dict | None, kind: str, key: str) -> str | None:
    data = load_web_places() if web_places is None else web_places
    query = data.get(kind, {}).get(key)
    if not query:
        return None
    base = data.get("baseUrl", "https://web.enterlocus.com/").rstrip("/") + "/"
    return f"{base}{query}"

COPY = {
    "en": {"gallery": "Gallery", "eyebrow": "Locus Gallery", "title": "Find a place for what’s next.",
           "intro": "Explore Views and Rooms for Locus.", "filters": "Filter Places",
           "search": "Search Places", "search_hint": "Search by name or mood", "all_places": "All Places",
           "views": "Views", "rooms": "Rooms", "all_access": "All access", "free": "Free",
           "supporter": "Supporter", "animated": "Animated", "sound": "With sound", "in_browser": "In browser", "try_web": "Try in browser", "reset": "Reset filters",
           "places": "All Places", "series": "Series", "count": "{count} places", "empty_title": "No places match these filters.",
           "empty_copy": "Try another search or reset filters.", "view": "View", "room": "Room",
           "get_app": "Get Locus on the App Store", "back": "Back to Gallery", "members": "Places in this series",
           "series_intro": "Explore related Places in Locus.", "available": "Available in Locus {version}.", "photos": "Rendered in Locus · Simulator", "open_photo": "Open photo {current} of {total}", "photo_strip": "Rendered photos", "previous_photo": "Previous photo", "next_photo": "Next photo", "close_photo": "Close photo", "photo_counter": "Photo {current} of {total}"},
    "zh-Hans": {"gallery": "画廊", "eyebrow": "Locus 画廊", "title": "为下一刻找到一个地方。", "intro": "探索 Locus 的 View 和 Room。", "filters": "筛选地点", "search": "搜索地点", "search_hint": "按名称或氛围搜索", "all_places": "所有地点", "views": "View", "rooms": "Room", "all_access": "所有访问权限", "free": "免费", "supporter": "支持者", "animated": "动态", "sound": "含声音", "in_browser": "网页可体验", "try_web": "在浏览器中体验", "reset": "重置筛选", "places": "所有地点", "series": "系列", "count": "{count} 个地点", "empty_title": "没有地点符合这些筛选条件。", "empty_copy": "换个搜索词，或重置筛选条件。", "view": "View", "room": "Room", "get_app": "在 App Store 获取 Locus", "back": "返回画廊", "members": "此系列中的地点", "series_intro": "在 Locus 中探索相关地点。", "available": "可在 Locus {version} 中使用。", "photos": "在 Locus 中渲染 · 模拟器", "open_photo": "打开第 {current} 张，共 {total} 张", "photo_strip": "渲染照片", "previous_photo": "上一张照片", "next_photo": "下一张照片", "close_photo": "关闭照片", "photo_counter": "第 {current} 张，共 {total} 张"},
    "zh-Hant": {"gallery": "藝廊", "eyebrow": "Locus 藝廊", "title": "為下一刻找到一個地方。", "intro": "探索 Locus 的 View 和 Room。", "filters": "篩選地點", "search": "搜尋地點", "search_hint": "依名稱或氛圍搜尋", "all_places": "所有地點", "views": "View", "rooms": "Room", "all_access": "所有存取權", "free": "免費", "supporter": "支持者", "animated": "動態", "sound": "含聲音", "in_browser": "網頁可體驗", "try_web": "在瀏覽器中體驗", "reset": "重設篩選", "places": "所有地點", "series": "系列", "count": "{count} 個地點", "empty_title": "沒有地點符合這些篩選條件。", "empty_copy": "換個搜尋詞，或重設篩選條件。", "view": "View", "room": "Room", "get_app": "在 App Store 取得 Locus", "back": "返回藝廊", "members": "此系列中的地點", "series_intro": "在 Locus 中探索相關地點。", "available": "可在 Locus {version} 中使用。", "photos": "在 Locus 中渲染 · 模擬器", "open_photo": "開啟第 {current} 張，共 {total} 張", "photo_strip": "渲染照片", "previous_photo": "上一張照片", "next_photo": "下一張照片", "close_photo": "關閉照片", "photo_counter": "第 {current} 張，共 {total} 張"},
    "ja": {"gallery": "ギャラリー", "eyebrow": "Locus ギャラリー", "title": "次の時間のための場所を見つけよう。", "intro": "Locus の View と Room をご覧ください。", "filters": "場所を絞り込む", "search": "場所を検索", "search_hint": "名前や雰囲気で検索", "all_places": "すべての場所", "views": "View", "rooms": "Room", "all_access": "すべてのアクセス", "free": "無料", "supporter": "Supporter", "animated": "アニメーション", "sound": "サウンドあり", "in_browser": "ブラウザ対応", "try_web": "ブラウザで体験", "reset": "絞り込みをリセット", "places": "すべての場所", "series": "シリーズ", "count": "{count} 件の場所", "empty_title": "条件に合う場所はありません。", "empty_copy": "別の語句で検索するか、絞り込みをリセットしてください。", "view": "View", "room": "Room", "get_app": "App Store で Locus を入手", "back": "ギャラリーに戻る", "members": "このシリーズの場所", "series_intro": "Locus で関連する場所を見つけましょう。", "available": "Locus {version} で利用できます。", "photos": "Locus でレンダリング · シミュレータ", "open_photo": "写真 {current} / {total} を開く", "photo_strip": "レンダリング写真", "previous_photo": "前の写真", "next_photo": "次の写真", "close_photo": "写真を閉じる", "photo_counter": "写真 {current} / {total}"},
    "ko": {"gallery": "갤러리", "eyebrow": "Locus 갤러리", "title": "다음 시간을 위한 장소를 찾아보세요.", "intro": "Locus의 View와 Room을 둘러보세요.", "filters": "장소 필터", "search": "장소 검색", "search_hint": "이름이나 분위기로 검색", "all_places": "모든 장소", "views": "View", "rooms": "Room", "all_access": "모든 이용 권한", "free": "무료", "supporter": "Supporter", "animated": "애니메이션", "sound": "사운드 포함", "in_browser": "브라우저 지원", "try_web": "브라우저에서 체험", "reset": "필터 재설정", "places": "모든 장소", "series": "시리즈", "count": "장소 {count}개", "empty_title": "이 필터에 맞는 장소가 없습니다.", "empty_copy": "다른 검색어를 입력하거나 필터를 재설정하세요.", "view": "View", "room": "Room", "get_app": "App Store에서 Locus 받기", "back": "갤러리로 돌아가기", "members": "이 시리즈의 장소", "series_intro": "Locus에서 관련 장소를 살펴보세요.", "available": "Locus {version}에서 이용할 수 있습니다.", "photos": "Locus에서 렌더링 · 시뮬레이터", "open_photo": "사진 {current}/{total} 열기", "photo_strip": "렌더링 사진", "previous_photo": "이전 사진", "next_photo": "다음 사진", "close_photo": "사진 닫기", "photo_counter": "사진 {current}/{total}"},
    "de": {"gallery": "Galerie", "eyebrow": "Locus Galerie", "title": "Finde einen Ort für das, was als Nächstes kommt.", "intro": "Entdecke Views und Räume für Locus.", "filters": "Orte filtern", "search": "Orte suchen", "search_hint": "Nach Name oder Stimmung suchen", "all_places": "Alle Orte", "views": "Views", "rooms": "Räume", "all_access": "Jeder Zugriff", "free": "Kostenlos", "supporter": "Supporter", "animated": "Animiert", "sound": "Mit Ton", "in_browser": "Im Browser", "try_web": "Im Browser testen", "reset": "Filter zurücksetzen", "places": "Alle Orte", "series": "Serien", "count": "{count} Orte", "empty_title": "Keine Orte entsprechen diesen Filtern.", "empty_copy": "Versuche eine andere Suche oder setze die Filter zurück.", "view": "View", "room": "Raum", "get_app": "Locus im App Store laden", "back": "Zurück zur Galerie", "members": "Orte in dieser Serie", "series_intro": "Entdecke zusammengehörige Orte in Locus.", "available": "Verfügbar in Locus {version}.", "photos": "In Locus gerendert · Simulator", "open_photo": "Foto {current} von {total} öffnen", "photo_strip": "Gerenderte Fotos", "previous_photo": "Vorheriges Foto", "next_photo": "Nächstes Foto", "close_photo": "Foto schließen", "photo_counter": "Foto {current} von {total}"},
    "fr": {"gallery": "Galerie", "eyebrow": "Galerie Locus", "title": "Trouvez un lieu pour la suite.", "intro": "Découvrez les Views et les Rooms de Locus.", "filters": "Filtrer les lieux", "search": "Rechercher des lieux", "search_hint": "Rechercher par nom ou ambiance", "all_places": "Tous les lieux", "views": "Views", "rooms": "Rooms", "all_access": "Tous les accès", "free": "Gratuit", "supporter": "Supporter", "animated": "Animé", "sound": "Avec son", "in_browser": "Dans le navigateur", "try_web": "Essayer dans le navigateur", "reset": "Réinitialiser les filtres", "places": "Tous les lieux", "series": "Séries", "count": "{count} lieux", "empty_title": "Aucun lieu ne correspond à ces filtres.", "empty_copy": "Essayez une autre recherche ou réinitialisez les filtres.", "view": "View", "room": "Room", "get_app": "Obtenir Locus sur l’App Store", "back": "Retour à la galerie", "members": "Lieux de cette série", "series_intro": "Découvrez des lieux associés dans Locus.", "available": "Disponible dans Locus {version}.", "photos": "Rendu dans Locus · Simulateur", "open_photo": "Ouvrir la photo {current} sur {total}", "photo_strip": "Photos rendues", "previous_photo": "Photo précédente", "next_photo": "Photo suivante", "close_photo": "Fermer la photo", "photo_counter": "Photo {current} sur {total}"},
    "es": {"gallery": "Galería", "eyebrow": "Galería de Locus", "title": "Encuentra un lugar para lo que viene.", "intro": "Explora las Views y Rooms de Locus.", "filters": "Filtrar lugares", "search": "Buscar lugares", "search_hint": "Busca por nombre o ambiente", "all_places": "Todos los lugares", "views": "Views", "rooms": "Rooms", "all_access": "Todo el acceso", "free": "Gratis", "supporter": "Supporter", "animated": "Animado", "sound": "Con sonido", "in_browser": "En navegador", "try_web": "Probar en el navegador", "reset": "Restablecer filtros", "places": "Todos los lugares", "series": "Series", "count": "{count} lugares", "empty_title": "Ningún lugar coincide con estos filtros.", "empty_copy": "Prueba otra búsqueda o restablece los filtros.", "view": "View", "room": "Room", "get_app": "Obtener Locus en App Store", "back": "Volver a la galería", "members": "Lugares de esta serie", "series_intro": "Explora lugares relacionados en Locus.", "available": "Disponible en Locus {version}.", "photos": "Renderizado en Locus · Simulador", "open_photo": "Abrir foto {current} de {total}", "photo_strip": "Fotos renderizadas", "previous_photo": "Foto anterior", "next_photo": "Foto siguiente", "close_photo": "Cerrar foto", "photo_counter": "Foto {current} de {total}"},
}

DISPLAY_ALBUM_COPY = {
    "en": {"cover": "Cover image", "strip": "Photos"},
    "zh-Hans": {"cover": "封面图片", "strip": "照片"},
    "zh-Hant": {"cover": "封面圖片", "strip": "照片"},
    "ja": {"cover": "カバー画像", "strip": "写真"},
    "ko": {"cover": "표지 이미지", "strip": "사진"},
    "de": {"cover": "Titelbild", "strip": "Fotos"},
    "fr": {"cover": "Image de couverture", "strip": "Photos"},
    "es": {"cover": "Imagen de portada", "strip": "Fotos"},
}

CREDIT_COPY = {
    "en": {"heading": "Credits", "creator": "Creator", "source": "Source", "license": "License", "changes": "Changes", "ai": "AI-generated"},
    "zh-Hans": {"heading": "署名", "creator": "创作者", "source": "来源", "license": "许可", "changes": "修改", "ai": "AI 生成"},
    "zh-Hant": {"heading": "署名", "creator": "創作者", "source": "來源", "license": "授權", "changes": "修改", "ai": "由 AI 生成"},
    "ja": {"heading": "クレジット", "creator": "作者", "source": "出典", "license": "ライセンス", "changes": "変更", "ai": "AI 生成"},
    "ko": {"heading": "크레딧", "creator": "제작자", "source": "출처", "license": "라이선스", "changes": "변경", "ai": "AI 생성"},
    "de": {"heading": "Credits", "creator": "Urheber", "source": "Quelle", "license": "Lizenz", "changes": "Änderungen", "ai": "KI-generiert"},
    "fr": {"heading": "Crédits", "creator": "Créateur", "source": "Source", "license": "Licence", "changes": "Modifications", "ai": "Généré par IA"},
    "es": {"heading": "Créditos", "creator": "Creador", "source": "Fuente", "license": "Licencia", "changes": "Cambios", "ai": "Generado con IA"},
}

PREVIEW_COPY = {
    "en": {"still": "Still preview", "animated": "Animated in Locus"},
    "zh-Hans": {"still": "静态预览", "animated": "在 Locus 中动态播放"},
    "zh-Hant": {"still": "靜態預覽", "animated": "在 Locus 中動態播放"},
    "ja": {"still": "静止プレビュー", "animated": "Locus ではアニメーション"},
    "ko": {"still": "정지 미리보기", "animated": "Locus에서 애니메이션"},
    "de": {"still": "Standbildvorschau", "animated": "In Locus animiert"},
    "fr": {"still": "Aperçu fixe", "animated": "Animé dans Locus"},
    "es": {"still": "Vista previa fija", "animated": "Animado en Locus"},
}

PHOTO_LABELS = {
    "en": {"front": "Front view", "left": "Left view", "right": "Right view", "alternate-seat": "Alternate seat"},
    "zh-Hans": {"front": "正面视角", "left": "左侧视角", "right": "右侧视角", "alternate-seat": "另一座位"},
    "zh-Hant": {"front": "正面視角", "left": "左側視角", "right": "右側視角", "alternate-seat": "另一座位"},
    "ja": {"front": "正面ビュー", "left": "左側ビュー", "right": "右側ビュー", "alternate-seat": "別の座席"},
    "ko": {"front": "정면 보기", "left": "왼쪽 보기", "right": "오른쪽 보기", "alternate-seat": "다른 좌석"},
    "de": {"front": "Vorderansicht", "left": "Linke Ansicht", "right": "Rechte Ansicht", "alternate-seat": "Anderer Sitzplatz"},
    "fr": {"front": "Vue de face", "left": "Vue de gauche", "right": "Vue de droite", "alternate-seat": "Autre siège"},
    "es": {"front": "Vista frontal", "left": "Vista izquierda", "right": "Vista derecha", "alternate-seat": "Otro asiento"},
}

SERIES_BACK_COPY = {
    "en": "Back to {title}", "zh-Hans": "返回{title}系列", "zh-Hant": "返回{title}系列",
    "ja": "{title}に戻る", "ko": "{title}(으)로 돌아가기", "de": "Zurück zu {title}",
    "fr": "Retour à {title}", "es": "Volver a {title}",
}

RELEASE_PREVIEW_COPY = {
    "en": {"badge": "Locus {version} preview", "available": "Coming in Locus {version}."},
    "zh-Hans": {"badge": "Locus {version} 预览", "available": "将在 Locus {version} 上架后推出。"},
    "zh-Hant": {"badge": "Locus {version} 預覽", "available": "將在 Locus {version} 上架後推出。"},
    "ja": {"badge": "Locus {version} プレビュー", "available": "Locus {version} で登場予定。"},
    "ko": {"badge": "Locus {version} 미리보기", "available": "Locus {version}에서 출시 예정입니다."},
    "de": {"badge": "Vorschau auf Locus {version}", "available": "Demnächst in Locus {version}."},
    "fr": {"badge": "Aperçu de Locus {version}", "available": "À venir dans Locus {version}."},
    "es": {"badge": "Avance de Locus {version}", "available": "Próximamente en Locus {version}."},
}

EXAMPLE_COPY = {
    "en": {"upcoming": "Coming in Locus {version}", "zip": "ZIP file (.locusplace)", "for_version": "For version {version}", "filter": "Examples", "files": "Example files", "package": "Place package", "source": "Blender source",
           "minimum": "Locus {version} or later", "more": "More examples", "license": "Locus Example License",
           "mb": "MB", "gb": "GB"},
    "zh-Hans": {"upcoming": "将在 Locus {version} 推出", "zip": "ZIP 文件（.locusplace）", "for_version": "对应 {version} 版", "filter": "示例", "files": "示例文件", "package": "地点包", "source": "Blender 源文件",
                "minimum": "Locus {version} 或更高版本", "more": "更多示例", "license": "Locus 示例许可",
                "mb": "MB", "gb": "GB"},
    "zh-Hant": {"upcoming": "將在 Locus {version} 推出", "zip": "ZIP 檔案（.locusplace）", "for_version": "對應 {version} 版", "filter": "範例", "files": "範例檔案", "package": "地點套件", "source": "Blender 原始檔",
                "minimum": "Locus {version} 或更新版本", "more": "更多範例", "license": "Locus 範例授權",
                "mb": "MB", "gb": "GB"},
    "ja": {"upcoming": "Locus {version} で登場予定", "zip": "ZIP ファイル（.locusplace）", "for_version": "バージョン {version} 用", "filter": "サンプル", "files": "サンプルファイル", "package": "場所のパッケージ", "source": "Blender ソース",
           "minimum": "Locus {version} 以降", "more": "その他のサンプル", "license": "Locus サンプルライセンス",
           "mb": "MB", "gb": "GB"},
    "ko": {"upcoming": "Locus {version}에서 출시 예정", "zip": "ZIP 파일(.locusplace)", "for_version": "버전 {version}용", "filter": "예제", "files": "예제 파일", "package": "장소 패키지", "source": "Blender 소스",
           "minimum": "Locus {version} 이상", "more": "더 많은 예제", "license": "Locus 예제 라이선스",
           "mb": "MB", "gb": "GB"},
    "de": {"upcoming": "Demnächst in Locus {version}", "zip": "ZIP-Datei (.locusplace)", "for_version": "Für Version {version}", "filter": "Beispiele", "files": "Beispieldateien", "package": "Ortspaket", "source": "Blender-Quelldatei",
           "minimum": "Locus {version} oder neuer", "more": "Weitere Beispiele", "license": "Locus-Beispiellizenz",
           "mb": "MB", "gb": "GB"},
    "fr": {"upcoming": "À venir dans Locus {version}", "zip": "Fichier ZIP (.locusplace)", "for_version": "Pour la version {version}", "filter": "Exemples", "files": "Fichiers d’exemple", "package": "Paquet du lieu", "source": "Source Blender",
           "minimum": "Locus {version} ou version ultérieure", "more": "Autres exemples",
           "license": "Licence d’exemple Locus", "mb": "Mo", "gb": "Go"},
    "es": {"upcoming": "Próximamente en Locus {version}", "zip": "Archivo ZIP (.locusplace)", "for_version": "Para la versión {version}", "filter": "Ejemplos", "files": "Archivos de ejemplo", "package": "Paquete del lugar", "source": "Fuente de Blender",
           "minimum": "Locus {version} o posterior", "more": "Más ejemplos", "license": "Licencia de ejemplo de Locus",
           "mb": "MB", "gb": "GB"},
}
DECIMAL_COMMA = {"de", "fr", "es"}
# Free Places deliberately not offered as examples, with the localized reason and a related example.
WITHHELD_EXAMPLES = {"destination.lakeshore-water-lab": "destination.cloud-garden-isles"}
WITHHELD_COPY = {
    "en": "Not available for download. Its 3D shoreline uses licensed assets that can’t be redistributed. For a lake with a 3D shore, see {link}.",
    "zh-Hans": "不提供下载。它的 3D 湖岸使用了获授权的素材，这些素材不允许再分发。想看带 3D 岸边的湖面示例，请参考{link}。",
    "zh-Hant": "不提供下載。它的 3D 湖岸使用了獲授權的素材，這些素材不允許再散布。想看帶 3D 岸邊的湖面範例，請參考{link}。",
    "ja": "ダウンロードはできません。3D の湖岸に、再配布できないライセンス素材を使っています。3D の岸辺がある湖の例は{link}をご覧ください。",
    "ko": "다운로드할 수 없습니다. 3D 호숫가에 재배포할 수 없는 라이선스 에셋을 사용했습니다. 3D 물가가 있는 호수 예제는 {link}에서 볼 수 있습니다.",
    "de": "Nicht zum Download verfügbar. Das 3D-Ufer verwendet lizenzierte Assets, die nicht weitergegeben werden dürfen. Ein Beispiel für einen See mit 3D-Ufer ist {link}.",
    "fr": "Non disponible au téléchargement. Sa rive en 3D utilise des ressources sous licence qui ne peuvent pas être redistribuées. Pour un lac avec une rive en 3D, voir {link}.",
    "es": "No disponible para descargar. Su orilla 3D usa recursos con licencia que no se pueden redistribuir. Para ver un lago con orilla 3D, consulta {link}.",
}

FEATURE_COPY = {
    "en": {"view-animation": "View animation", "background-sound": "Background sound", "room-tv": "Room TV", "clouds": "Cloud sea", "cloud-sea": "3D Cloud Sea", "repeatable-modules": "Repeatable modules", "atmospheric-mist": "Atmospheric mist", "particles": "Particles", "video": "Video", "room-animation": "Room animation", "water": "Water", "flowing-water": "Flowing water",
           "shore": "Shore", "midground": "3D midground", "day-night": "Day and night",
           "procedural-sky": "Procedural sky", "celestial": "Celestial bodies", "sound": "Spatial sound",
           "music": "Music", "light-layers": "Light layers", "baked-irradiance": "Baked irradiance",
           "interactive-states": "Interactive states", "generated-furniture": "Generated furniture"},
    "zh-Hans": {"view-animation": "View 动画", "background-sound": "背景音", "room-tv": "Room 电视", "clouds": "云海", "cloud-sea": "3D 体积云海", "repeatable-modules": "可重复建筑模块", "atmospheric-mist": "大气雾化", "particles": "粒子效果", "video": "视频", "room-animation": "Room 动画", "water": "水面", "flowing-water": "流水",
                "shore": "海岸", "midground": "3D 中景", "day-night": "昼夜", "procedural-sky": "程序化天空",
                "celestial": "天体", "sound": "空间音效", "music": "音乐", "light-layers": "光照层",
                "baked-irradiance": "烘焙辐照度光照", "interactive-states": "交互状态",
                "generated-furniture": "AI 生成家具"},
    "zh-Hant": {"view-animation": "View 動畫", "background-sound": "背景音", "room-tv": "Room 電視", "clouds": "雲海", "cloud-sea": "3D 體積雲海", "repeatable-modules": "可重複建築模組", "atmospheric-mist": "大氣霧化", "particles": "粒子效果", "video": "影片", "room-animation": "Room 動畫", "water": "水面", "flowing-water": "流水",
                "shore": "海岸", "midground": "3D 中景", "day-night": "晝夜", "procedural-sky": "程序化天空",
                "celestial": "天體", "sound": "空間音效", "music": "音樂", "light-layers": "光照層",
                "baked-irradiance": "烘焙輻照度光照", "interactive-states": "互動狀態",
                "generated-furniture": "AI 生成家具"},
    "ja": {"view-animation": "View アニメーション", "background-sound": "背景音", "room-tv": "Room テレビ", "clouds": "雲海", "cloud-sea": "3D 雲海", "repeatable-modules": "反復モジュール", "atmospheric-mist": "大気ミスト", "particles": "パーティクル", "video": "動画", "room-animation": "Room アニメーション", "water": "水面", "flowing-water": "流れる水",
           "shore": "海岸", "midground": "3D ミッドグラウンド", "day-night": "昼と夜", "procedural-sky": "プロシージャルな空",
           "celestial": "天体", "sound": "空間サウンド", "music": "音楽", "light-layers": "ライトレイヤー",
           "baked-irradiance": "ベイク済みイラディアンス", "interactive-states": "インタラクティブ状態",
           "generated-furniture": "AI 生成の家具"},
    "ko": {"view-animation": "View 애니메이션", "background-sound": "배경음", "room-tv": "Room TV", "clouds": "운해", "cloud-sea": "3D 볼류메트릭 운해", "repeatable-modules": "반복 모듈", "atmospheric-mist": "대기 안개", "particles": "파티클", "video": "동영상", "room-animation": "Room 애니메이션", "water": "수면", "flowing-water": "흐르는 물",
           "shore": "해안", "midground": "3D 중경", "day-night": "낮과 밤", "procedural-sky": "절차적 하늘",
           "celestial": "천체", "sound": "공간 사운드", "music": "음악", "light-layers": "조명 레이어",
           "baked-irradiance": "베이크된 조도 라이트맵", "interactive-states": "인터랙티브 상태",
           "generated-furniture": "AI 생성 가구"},
    "de": {"view-animation": "View-Animation", "background-sound": "Hintergrundton", "room-tv": "Raum-TV", "clouds": "Wolkenmeer", "cloud-sea": "3D-Wolkenmeer", "repeatable-modules": "Wiederholbare Module", "atmospheric-mist": "Atmosphärischer Nebel", "particles": "Partikel", "video": "Video", "room-animation": "Raumanimation", "water": "Wasser", "flowing-water": "Fließendes Wasser",
           "shore": "Küste", "midground": "3D-Mittelgrund", "day-night": "Tag und Nacht",
           "procedural-sky": "Prozeduraler Himmel", "celestial": "Himmelskörper", "sound": "Raumklang",
           "music": "Musik", "light-layers": "Lichtebenen", "baked-irradiance": "Gebackene Beleuchtungsstärke",
           "interactive-states": "Interaktive Zustände", "generated-furniture": "KI-generierte Möbel"},
    "fr": {"view-animation": "Animation de la View", "background-sound": "Son d’ambiance", "room-tv": "TV de Room", "clouds": "Mer de nuages", "cloud-sea": "Mer de nuages 3D", "repeatable-modules": "Modules répétables", "atmospheric-mist": "Brume atmosphérique", "particles": "Particules", "video": "Vidéo", "room-animation": "Animation de Room", "water": "Eau", "flowing-water": "Eau courante",
           "shore": "Rivage", "midground": "Plan intermédiaire 3D", "day-night": "Jour et nuit",
           "procedural-sky": "Ciel procédural", "celestial": "Corps célestes", "sound": "Son spatial",
           "music": "Musique", "light-layers": "Calques lumineux", "baked-irradiance": "Éclairement cuit",
           "interactive-states": "États interactifs", "generated-furniture": "Mobilier généré par IA"},
    "es": {"view-animation": "Animación de la vista", "background-sound": "Sonido de fondo", "room-tv": "TV de Room", "clouds": "Mar de nubes", "cloud-sea": "Mar de nubes 3D", "repeatable-modules": "Módulos repetibles", "atmospheric-mist": "Niebla atmosférica", "particles": "Partículas", "video": "Vídeo", "room-animation": "Animación de Room", "water": "Agua", "flowing-water": "Agua en movimiento",
           "shore": "Orilla", "midground": "Plano medio 3D", "day-night": "Día y noche",
           "procedural-sky": "Cielo procedural", "celestial": "Cuerpos celestes", "sound": "Sonido espacial",
           "music": "Música", "light-layers": "Capas de luz", "baked-irradiance": "Irradiancia horneada",
           "interactive-states": "Estados interactivos", "generated-furniture": "Muebles generados con IA"},
}

SCENE_COPY = {
    "en": {"scenes": "Scenes", "scene": "Scene", "scene_series": "Scene Series", "scene_count": "{count} scenes",
           "scene_intro": "Curated Room and View pairings you can open in Locus or download as pure-recipe .locusplace templates.",
           "paired_room": "Room", "paired_view": "View", "room_portal": "Room Portal",
           "fixed_time": "Fixed time · {hour}", "download_heading": "Scene package",
           "download_label": "Scene recipe (.locusplace)",
           "download_note": "Pure-recipe Scene template. Does not consume Free Room or View import slots.",
           "members": "Scenes in this series", "back_scenes": "Back to Scenes",
           "guide_link": "How Scenes work", "create_link": "Make your own Scene"},
    "zh-Hans": {"scenes": "场景", "scene": "场景", "scene_series": "场景系列", "scene_count": "{count} 个场景",
                "scene_intro": "精选房间与景观搭配，可在 Locus 中直接体验，或下载为纯配方 .locusplace 模板。",
                "paired_room": "房间", "paired_view": "景观", "room_portal": "房间传送门",
                "fixed_time": "固定时间 · {hour}", "download_heading": "场景包下载",
                "download_label": "场景配方（.locusplace）",
                "download_note": "纯配方场景模板，不占用免费房间或景观导入配额。",
                "members": "此系列中的场景", "back_scenes": "返回场景",
                "guide_link": "如何使用场景", "create_link": "创作你自己的场景"},
    "zh-Hant": {"scenes": "場景", "scene": "場景", "scene_series": "場景系列", "scene_count": "{count} 個場景",
                "scene_intro": "精選房間與景觀搭配，可在 Locus 中直接體驗，或下載為純配方 .locusplace 範本。",
                "paired_room": "房間", "paired_view": "景觀", "room_portal": "房間傳送門",
                "fixed_time": "固定時間 · {hour}", "download_heading": "場景套件下載",
                "download_label": "場景配方（.locusplace）",
                "download_note": "純配方場景範本，不佔用免費房間或景觀匯入配額。",
                "members": "此系列中的場景", "back_scenes": "返回場景",
                "guide_link": "如何使用場景", "create_link": "創作你自己的場景"},
    "ja": {"scenes": "シーン", "scene": "シーン", "scene_series": "シーンシリーズ", "scene_count": "{count} 件のシーン",
           "scene_intro": "Locus で開いたり、純レシピの .locusplace テンプレートとしてダウンロードできるルームとビューの組み合わせ。",
           "paired_room": "ルーム", "paired_view": "ビュー", "room_portal": "ルームポータル",
           "fixed_time": "固定時刻 · {hour}", "download_heading": "シーンパッケージ",
           "download_label": "シーンレシピ（.locusplace）",
           "download_note": "純レシピのシーンテンプレートです。無料のルーム / ビューのインポート枠を消費しません。",
           "members": "このシリーズのシーン", "back_scenes": "シーンに戻る",
           "guide_link": "シーンの使い方", "create_link": "独自のシーンを作る"},
    "ko": {"scenes": "씬", "scene": "씬", "scene_series": "씬 시리즈", "scene_count": "{count}개의 씬",
           "scene_intro": "Locus에서 바로 열거나 순수 레시피 .locusplace 템플릿으로 다운로드할 수 있는 룸과 뷰 조합입니다.",
           "paired_room": "룸", "paired_view": "뷰", "room_portal": "룸 포털",
           "fixed_time": "고정 시각 · {hour}", "download_heading": "씬 패키지",
           "download_label": "씬 레시피 (.locusplace)",
           "download_note": "순수 레시피 씬 템플릿이며 무료 룸/뷰 가져오기 한도를 소모하지 않습니다.",
           "members": "이 시리즈의 씬", "back_scenes": "씬으로 돌아가기",
           "guide_link": "씬 사용 방법", "create_link": "나만의 씬 만들기"},
    "de": {"scenes": "Szenen", "scene": "Szene", "scene_series": "Szenen-Serie", "scene_count": "{count} Szenen",
           "scene_intro": "Kuratierte Room- und View-Kombinationen für Locus — direkt nutzbar oder als reine Rezept-Vorlage (.locusplace) zum Herunterladen.",
           "paired_room": "Room", "paired_view": "View", "room_portal": "Room Portal",
           "fixed_time": "Feste Uhrzeit · {hour}", "download_heading": "Szenen-Paket",
           "download_label": "Szenen-Rezept (.locusplace)",
           "download_note": "Reine Rezept-Vorlage. Verbraucht keine kostenlosen Room- oder View-Importplätze.",
           "members": "Szenen in dieser Serie", "back_scenes": "Zurück zu Szenen",
           "guide_link": "So funktionieren Szenen", "create_link": "Eigene Szene erstellen"},
    "fr": {"scenes": "Scènes", "scene": "Scène", "scene_series": "Série de scènes", "scene_count": "{count} scènes",
           "scene_intro": "Associations Room et View sélectionnées pour Locus, prêtes à ouvrir ou à télécharger comme modèles .locusplace.",
           "paired_room": "Room", "paired_view": "View", "room_portal": "Room Portal",
           "fixed_time": "Heure fixe · {hour}", "download_heading": "Paquet de scène",
           "download_label": "Recette de scène (.locusplace)",
           "download_note": "Modèle de scène purement déclaratif. Ne consomme aucun quota gratuit d’importation de Room ou de View.",
           "members": "Scènes de cette série", "back_scenes": "Retour aux Scènes",
           "guide_link": "Utiliser les Scènes", "create_link": "Créer votre propre Scène"},
    "es": {"scenes": "Escenas", "scene": "Escena", "scene_series": "Serie de escenas", "scene_count": "{count} escenas",
           "scene_intro": "Combinaciones seleccionadas de Room y View para Locus, listas para abrir o descargar como plantillas .locusplace.",
           "paired_room": "Room", "paired_view": "View", "room_portal": "Room Portal",
           "fixed_time": "Hora fija · {hour}", "download_heading": "Paquete de escena",
           "download_label": "Receta de escena (.locusplace)",
           "download_note": "Plantilla de escena de receta pura. No consume cupos gratuitos de importación de Room o View.",
           "members": "Escenas de esta serie", "back_scenes": "Volver a Escenas",
           "guide_link": "Cómo usar Escenas", "create_link": "Crear tu propia Escena"},
}

SERIES_COPY = {
    "en": "Part of", "zh-Hans": "所属系列", "zh-Hant": "所屬系列", "ja": "シリーズ",
    "ko": "시리즈", "de": "Teil von", "fr": "Fait partie de", "es": "Parte de",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def locale_url(path: str, locale: str) -> str:
    prefix = "" if locale == "en" else f"/{locale}"
    return f"{prefix}{path}"


def public_url(path: str, locale: str) -> str:
    return SITE + locale_url(path, locale)


def localize(item: dict, locale: str) -> dict:
    localized = item.get("localizations", {}).get(locale, {}) if locale != "en" else {}
    return {**item, "title": localized.get("title") or item["title"],
            "description": localized.get("description") or item.get("description", ""),
            "searchTerms": localized.get("searchTerms") or item.get("searchTerms", [])}


def image_markup(image: dict, alt: str, loading: str = "lazy", css_class: str = "gallery-card-image") -> str:
    return (f'<img class="{css_class}" src="{esc(image["url"])}" width="{int(image["width"])}" '
            f'height="{int(image["height"])}" loading="{loading}" decoding="async" alt="{esc(alt)}">')


def newest_date(item: dict) -> float:
    """Return a normalized UTC sort key for the Library's added/updated semantics."""
    values = []
    for value in (item.get("addedAt"), item.get("updatedAt")):
        if not value:
            continue
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        values.append(parsed.astimezone(timezone.utc).timestamp())
    return max(values, default=float("-inf"))


def newest_first(items: list[dict]) -> list[dict]:
    """Sort dated Places like the Library, with localized titles breaking ties."""
    titled = sorted(enumerate(items), key=lambda pair: (pair[1]["title"].casefold(), pair[0]))
    return [item for _index, item in sorted(titled, key=lambda pair: newest_date(pair[1]), reverse=True)]


def eligible_series(places: list[dict], series: list[dict]) -> list[dict]:
    """Return the first eligible owner for each public Place, in catalog order."""
    by_id = {place["id"]: place for place in places}
    claimed: set[str] = set()
    result = []
    for source_index, item in enumerate(series):
        members = [by_id[member] for member in item.get("members", [])
                   if member in by_id and member not in claimed]
        kinds = {member["type"] for member in members}
        kind = item.get("type") or (next(iter(kinds)) if len(kinds) == 1 else None)
        if kind not in {"view", "room"} or kinds != {kind} or len(members) < 2:
            continue
        claimed.update(member["id"] for member in members)
        result.append({"series": item, "members": newest_first(members), "type": kind,
                       "source_index": source_index})
    return result


def collection_order(places: list[dict], series: list[dict]) -> list[dict]:
    groups = eligible_series(places, series)
    claimed = {member["id"] for group in groups for member in group["members"]}
    items = ([{"kind": "series", **group, "date": max(newest_date(member) for member in group["members"]),
               "title": group["series"]["title"]} for group in groups] +
             [{"kind": "place", "place": place, "date": newest_date(place), "title": place["title"],
               "source_index": index} for index, place in enumerate(places) if place["id"] not in claimed])
    titled = sorted(items, key=lambda item: (item["title"].casefold(), item["source_index"]))
    return sorted(titled, key=lambda item: item["date"], reverse=True)


def card_cover_members(item: dict, members: list[dict]) -> list[dict]:
    cover = item.get("cover", [])
    if isinstance(cover, str):
        cover = [cover]
    by_id = {member["id"]: member for member in members}
    selected = [by_id[member_id] for member_id in cover if member_id in by_id]
    selected += [member for member in members if member not in selected]
    return selected[:3]


def series_image(item: dict, places: list[dict]) -> dict | None:
    if item.get("image"):
        return item["image"]
    hero = item.get("heroMember")
    member = next((place for place in places if place["id"] == hero), None)
    if not member:
        member = next((place for place in places if place["id"] in item.get("members", [])), None)
    return member["image"] if member else None


def nav(locale: str, current: str) -> str:
    root = locale_url('/', locale)
    c = COPY[locale]
    def link(path: str, label: str, key: str) -> str:
        value = f'{root}{path}'
        current_attribute = ' aria-current="page"' if current == key else ''
        return f'<a{current_attribute} href="{value}">{esc(label)}</a>'
    return (f'<header class="site-header"><a class="brand" href="{root}" aria-label="Locus home"><span class="brand-mark" aria-hidden="true"><span></span></span><span>Locus</span></a>'
            f'<nav aria-label="Primary navigation">{link("whats-new/", "What’s New", "whats-new")}{link("gallery/", c["gallery"], "gallery")}{link("tutorials/", "Tutorials", "tutorials")}{link("faq/", "FAQ", "faq")}{link("support/", "Support", "support")}<a href="https://www.reddit.com/r/EnterLocus/">Community</a><button class="search-trigger" type="button" hidden aria-haspopup="dialog"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg>Search</button></nav></header>')


def footer(locale: str) -> str:
    root = locale_url('/', locale)
    c = COPY[locale]
    return (f'<footer><div><span class="brand-footer">Locus</span><span>Locus for Apple Vision Pro.</span></div><nav aria-label="Footer navigation">'
            f'<a href="{root}whats-new/">What’s New</a><a href="{root}gallery/">{esc(c["gallery"])}</a><a href="{root}tutorials/">Tutorials</a><a href="{root}faq/">FAQ</a><a href="{root}support/">Support</a><a href="{root}privacy/">Privacy</a><a href="https://www.reddit.com/r/EnterLocus/">Community</a><a href="https://github.com/EnterLocus/locus-support/issues/new?template=bug.yml">Report a Bug</a></nav></footer>')


def document(locale: str, title: str, description: str, path: str, body: str) -> str:
    canonical = public_url(path, locale)
    alternates = ''.join(f'<link rel="alternate" hreflang="{tag}" href="{public_url(path, tag)}">' for tag in LOCALES)
    return f'''<!doctype html>
<html lang="{locale}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#111111">
<title>{esc(title)}</title><meta name="description" content="{esc(description)}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:type" content="website"><meta property="og:url" content="{canonical}"><meta property="og:image" content="https://enterlocus.com/assets/social-preview-spatial-20261106.jpg"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(description)}"><meta name="twitter:image" content="https://enterlocus.com/assets/social-preview-spatial-20261106.jpg"><link rel="canonical" href="{canonical}">{alternates}<link rel="alternate" hreflang="x-default" href="{public_url(path, "en")}"><link rel="icon" type="image/png" href="/assets/favicon.png"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png"><link rel="stylesheet" href="/assets/site.css"><link rel="stylesheet" href="/assets/gallery.css"><link rel="stylesheet" href="/assets/search.css"><script>window.LocusLocalization={{"locale":{json.dumps(locale)},"strings":{{}}}};</script><script src="/assets/gallery.js" defer></script><script type="module" src="/assets/search.js"></script><script src="/assets/site.js" defer></script></head><body><a class="skip-link" href="#main">Skip to content</a>{nav(locale, "gallery")}<main data-pagefind-body id="main">{body}</main>{footer(locale)}</body></html>'''


def badges(place: dict, c: dict, locale: str, has_web: bool = False) -> str:
    items = [f'<span class="gallery-badge">{esc(c[place["type"]])}</span>',
             f'<span class="gallery-badge {"warm" if place["access"] == "supporter" else ""}">{esc(c[place["access"]])}</span>']
    if place.get("animated"):
        items.append(f'<span class="gallery-badge">{esc(PREVIEW_COPY[locale]["animated"])}</span>')
    if place.get("hasSound"):
        items.append(f'<span class="gallery-badge">{esc(c["sound"])}</span>')
    if has_web and not place.get("previewRelease"):
        items.append(f'<span class="gallery-badge">{esc(c["in_browser"])}</span>')
    if place.get("previewRelease"):
        label = RELEASE_PREVIEW_COPY[locale]["badge"].format(version=place["previewRelease"])
        items.append(f'<span class="gallery-badge release-preview">{esc(label)}</span>')
    return ''.join(items)


def credits_markup(place: dict, locale: str) -> str:
    credits = place.get("credits")
    if not credits:
        return ""
    c = CREDIT_COPY[locale]
    rows = []
    if credits.get("creator"):
        rows.append((c["creator"], esc(credits["creator"])))
    if credits.get("credit"):
        credit = esc(credits["credit"]).replace('CC BY 4.0',
            '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>')
        rows.append((c["heading"], credit))
    if credits.get("sourceURL"):
        url = esc(credits["sourceURL"])
        rows.append((c["source"], f'<a href="{url}">{url}</a>'))
    if credits.get("licenseName"):
        value = esc(credits["licenseName"])
        if credits.get("licenseURL"):
            url = esc(credits["licenseURL"])
            value = f'<a href="{url}">{value}</a>'
        rows.append((c["license"], value))
    if credits.get("modification"):
        rows.append((c["changes"], esc(credits["modification"])))
    if credits.get("aiGenerated"):
        provider = esc(credits["aiProvider"]) if credits.get("aiProvider") else esc(c["ai"])
        rows.append((c["ai"], provider))
    if not rows:
        return ""
    values = ''.join(f'<dt>{esc(label)}</dt><dd>{value}</dd>' for label, value in rows)
    return f'<section class="gallery-credits"><h2>{esc(c["heading"])}</h2><dl>{values}</dl></section>'


DOWNLOAD_ICON = ('<svg class="gallery-example-icon" viewBox="0 0 24 24" width="18" height="18" fill="none" '
                 'stroke="currentColor" stroke-width="1.7" aria-hidden="true" focusable="false">'
                 '<path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 19.5h14"/></svg>')


def format_bytes(count: int, locale: str) -> str:
    copy = EXAMPLE_COPY[locale]
    value, unit = (count / 1e9, copy["gb"]) if count >= 1e9 else (max(count / 1e6, 0.1), copy["mb"])
    text = f"{value:.1f}"
    return f'{text.replace(".", ",") if locale in DECIMAL_COMMA else text} {unit}'


def example_markup(example: dict, locale: str, heading: bool = True) -> str:
    """Compact download block: package, optional Blender source, features, license."""
    copy = EXAMPLE_COPY[locale]
    package, source = example["package"], example.get("source")

    def row(label: str, meta: list[str], record: dict) -> str:
        details = " · ".join(meta)
        return (f'<li><a class="gallery-example-file" href="{esc(record["url"])}" download="{esc(record["fileName"])}">'
                f'<span class="gallery-example-name">{esc(label)}</span>'
                f'<span class="gallery-example-meta">{esc(details)}</span>{DOWNLOAD_ICON}</a></li>')

    def group(record: dict, app_version: str, show_features: bool = True) -> str:
        package, source = record["package"], record.get("source")
        rows = [row(copy["package"], [package["contentVersion"], copy["zip"], format_bytes(package["byteCount"], locale),
                                      copy["minimum"].format(version=app_version).replace("Locus ", "Locus\u00a0")], package)]
        if source:
            meta = ([] if source["sourceVersion"] == package["contentVersion"]
                    else [copy["for_version"].format(version=source["sourceVersion"])])
            meta += [f'Blender {source["blenderVersion"]}', format_bytes(source["byteCount"], locale)]
            rows.append(row(copy["source"], meta, source))
        features = " · ".join(FEATURE_COPY[locale][feature] for feature in record["features"]) if show_features else ""
        feature_markup = f'<p class="gallery-example-features">{esc(features)}</p>' if features else ""
        note = f'<p class="gallery-example-note">{esc(record["notes"])}</p>' if record.get("notes") else ""
        return f'<ul class="gallery-example-files">{"".join(rows)}</ul>{note}{feature_markup}'

    current = group(example, package["minimumAppVersion"])
    upcoming = example.get("upcoming")
    later = ""
    if upcoming:
        # Shown before that App is public; release closeout promotes it to the main entry.
        heading_id = f'example-upcoming-{esc(example["packageID"]).replace(".", "-")}'
        later = (f'<div class="gallery-example-upcoming" role="group" aria-labelledby="{heading_id}" '
                 f'data-gallery-example-upcoming="{esc(upcoming["appVersion"])}">'
                 f'<h3 class="gallery-example-heading" id="{heading_id}">{esc(copy["upcoming"].format(version=upcoming["appVersion"]))}</h3>'
                 f'{group(upcoming, upcoming["appVersion"], upcoming["features"] != example["features"])}</div>')
    license_id = example["license"]
    license_name = copy["license"] if license_id == "LicenseRef-EnterLocus-Example" else "Creative Commons CC BY 4.0"
    license_link = (f'<a class="gallery-example-license" href="{locale_url(place_examples.LICENSE_PATHS[license_id], locale)}">'
                    f'{esc(license_name)}</a>')
    title = f'<h2 class="gallery-example-heading" id="example-files">{esc(copy["files"])}</h2>' if heading else ""
    labelled = ' aria-labelledby="example-files"' if heading else ""
    return (f'<section class="gallery-example" data-gallery-example="{esc(example["packageID"])}"{labelled}>{title}'
            f'{current}{later}{license_link}</section>')


def withheld_markup(place: dict, manifest: dict, locale: str) -> str:
    """Explain why a free Place offers no example download."""
    related_id = WITHHELD_EXAMPLES.get(place["id"])
    related = next((item for item in manifest.get("places", []) if item["id"] == related_id), None)
    if related is None:
        return ""
    related = localize(related, locale)
    link = (f'<a href="{locale_url("/gallery/place/" + quote(related["slug"]) + "/", locale)}">'
            f'{esc(related["title"])}</a>')
    text = esc(WITHHELD_COPY[locale]).replace("{link}", link)
    return (f'<section class="gallery-example" data-gallery-example-withheld="{esc(place["id"])}" aria-labelledby="example-files">'
            f'<h2 class="gallery-example-heading" id="example-files">{esc(EXAMPLE_COPY[locale]["files"])}</h2>'
            f'<p class="gallery-example-withheld">{text}</p></section>')


def extra_example_card(example: dict, locale: str) -> str:
    """An example whose Place is not in the Gallery, shown only with the Examples filter."""
    kind = COPY[locale][example["kind"]]
    search = " ".join([example["title"], kind, *(FEATURE_COPY[locale][feature] for feature in example["features"])]).lower()
    animated = 'true' if {'view-animation', 'room-animation'} & set(example['features']) else 'false'
    sound = 'true' if {'sound', 'background-sound', 'music'} & set(example['features']) else 'false'
    return (f'<article class="gallery-example-card" data-gallery-example-extra data-type="{esc(example["kind"])}" '
            f'data-access="free" data-animated="{animated}" data-sound="{sound}" data-example="true" data-web="false" data-search="{esc(search)}"><p class="gallery-preview-note">{esc(kind)}</p>'
            f'<h3>{esc(example["title"])}</h3>{example_markup(example, locale, heading=False)}</article>')


def place_card(place: dict, locale: str, series_titles: list[str] | None = None,
               recent_order: int | None = None, return_series: str | None = None,
               has_example: bool = False, has_web: bool = False) -> str:
    c = COPY[locale]
    search = ' '.join(term for term in [place["title"], place.get("description", ""), *place.get("searchTerms", []), *(series_titles or [])] if term).lower()
    path = locale_url(f'/gallery/place/{quote(place["slug"])}/', locale)
    if return_series:
        path += "?series=" + quote(return_series, safe="")
    membership = f' data-series-member="true"' if series_titles else ''
    recent = f' data-gallery-recent-order="{int(recent_order)}"' if recent_order is not None else ''
    web_flag = has_web and not place.get("previewRelease")
    return f'''<article class="gallery-card" data-gallery-card{membership}{recent} data-type="{esc(place["type"])}" data-access="{esc(place["access"])}" data-animated="{str(bool(place.get("animated"))).lower()}" data-sound="{str(bool(place.get("hasSound"))).lower()}" data-example="{str(has_example).lower()}" data-web="{str(web_flag).lower()}" data-search="{esc(search)}"><a href="{path}">{image_markup(place["image"], place["title"])}<div class="gallery-card-copy"><span class="gallery-preview-note">{esc(PREVIEW_COPY[locale]["still"])}</span><h3>{esc(place["title"])}</h3><p>{esc(place.get("description", ""))}</p><div class="gallery-badges">{badges(place, c, locale, has_web=web_flag)}</div></div></a></article>'''


def series_card(item: dict, members: list[dict], kind: str, locale: str) -> str:
    c = COPY[locale]
    path = locale_url(f'/gallery/series/{quote(item["id"])}/', locale)
    covers = ''.join(image_markup(member["image"], member["title"], css_class="gallery-collage-image")
                     for member in card_cover_members(item, members))
    return f'''<article class="gallery-card gallery-series-card" data-gallery-series-card data-type="{esc(kind)}"><a href="{path}"><div class="gallery-series-collage" aria-hidden="true">{covers}</div><div class="gallery-card-copy"><span class="gallery-preview-note">{esc(c["series"])}</span><h3>{esc(item["title"])}</h3><p>{esc(item.get("description", c["series_intro"]))}</p></div></a></article>'''


def format_hour(hour: float) -> str:
    whole = int(hour) % 24
    minutes = int(round((hour - int(hour)) * 60)) % 60
    return f"{whole:02d}:{minutes:02d}"


def format_size_short(count: int, locale: str) -> str:
    if count < 100_000:
        kb = max(1, round(count / 1024))
        return f"{kb} KB"
    return format_bytes(count, locale)


def scene_card(scene: dict, locale: str, series_titles: list[str] | None = None,
               return_series: str | None = None, has_web: bool = False) -> str:
    c = COPY[locale]
    sc = SCENE_COPY[locale]
    search = ' '.join(term for term in [
        scene["title"], scene.get("description", ""), scene.get("roomTitle", ""),
        scene.get("viewTitle", ""), *(series_titles or [])
    ] if term).lower()
    path = locale_url(f'/gallery/scene/{quote(scene["slug"])}/', locale)
    if return_series:
        path += "?series=" + quote(return_series, safe="")
    img = image_markup(scene["image"], scene["title"]) if scene.get("image") else ""
    badges_html = (f'<span class="gallery-badge">{esc(sc["scene"])}</span>'
                   f'<span class="gallery-badge {"warm" if scene["access"] == "supporter" else ""}">{esc(c[scene["access"]])}</span>')
    if scene.get("dayCycleMode") == "fixed" and scene.get("fixedHour") is not None:
        badges_html += f'<span class="gallery-badge">{esc(sc["fixed_time"].format(hour=format_hour(scene["fixedHour"])))}</span>'
    if has_web:
        badges_html += f'<span class="gallery-badge">{esc(c["in_browser"])}</span>'
    membership = ' data-series-member="true"' if series_titles else ''
    has_dl = bool(scene.get("download"))
    return f'''<article class="gallery-card" data-gallery-scene-card{membership} data-access="{esc(scene["access"])}" data-example="{str(has_dl).lower()}" data-web="{str(bool(has_web)).lower()}" data-search="{esc(search)}"><a href="{path}">{img}<div class="gallery-card-copy"><span class="gallery-preview-note">{esc(sc["scene"])}</span><h3>{esc(scene["title"])}</h3><p>{esc(scene.get("description", ""))}</p><div class="gallery-badges">{badges_html}</div></div></a></article>'''


def scene_series_card(item: dict, members: list[dict], locale: str) -> str:
    sc = SCENE_COPY[locale]
    path = locale_url(f'/gallery/scene-series/{quote(item["id"])}/', locale)
    cover_members = [m for m in card_cover_members(item, members) if m.get("image")]
    covers = ''.join(image_markup(m["image"], m["title"], css_class="gallery-collage-image") for m in cover_members)
    return f'''<article class="gallery-card gallery-series-card" data-gallery-scene-series-card><a href="{path}"><div class="gallery-series-collage" aria-hidden="true">{covers}</div><div class="gallery-card-copy"><span class="gallery-preview-note">{esc(sc["scene_series"])}</span><h3>{esc(item["title"])}</h3><p>{esc(item.get("description", sc["scene_intro"]))}</p></div></a></article>'''


def scene_min_app_display(download: dict) -> str:
    raw = download.get("minimumAppVersion", "1.7.0")
    parts = tuple(int(x) for x in raw.split("."))
    return "1.7.0" if parts < (1, 7, 0) else raw


def scene_page(scene: dict, places_by_id: dict, scenes_manifest: dict, locale: str,
               app_version: str = "2.0.0", web_places: dict | None = None) -> str:
    c = COPY[locale]
    sc = SCENE_COPY[locale]
    ec = EXAMPLE_COPY[locale]
    web_url = web_url_for(web_places, "scenes", scene["slug"])
    room = places_by_id.get(scene.get("roomID")) if scene.get("roomID") else None
    view = places_by_id.get(scene["viewID"])
    pair_links = []
    if room:
        rl = localize(room, locale)
        pair_links.append(f'<a href="{locale_url("/gallery/place/" + quote(room["slug"]) + "/", locale)}">{esc(sc["paired_room"])}: {esc(rl["title"])}</a>')
    else:
        pair_links.append(f'<span>{esc(sc["paired_room"])}: {esc(sc["room_portal"])}</span>')
    if view:
        vl = localize(view, locale)
        pair_links.append(f'<a href="{locale_url("/gallery/place/" + quote(view["slug"]) + "/", locale)}">{esc(sc["paired_view"])}: {esc(vl["title"])}</a>')
    series = [localize(item, locale) for item in scenes_manifest.get("series", []) if scene["id"] in item.get("members", [])]
    memberships = ''.join(
        f'<a href="{locale_url("/gallery/scene-series/" + quote(item["id"]) + "/", locale)}">{esc(item["title"])}</a>'
        for item in series)
    membership_markup = f'<div class="gallery-membership"><span>{esc(SERIES_COPY[locale])}</span>{memberships}</div>' if memberships else ''
    pair_markup = f'<div class="gallery-membership">{"".join(pair_links)}</div>'
    badge_items = [
        f'<span class="gallery-badge">{esc(sc["scene"])}</span>',
        f'<span class="gallery-badge {"warm" if scene["access"] == "supporter" else ""}">{esc(c[scene["access"]])}</span>',
    ]
    if scene.get("dayCycleMode") == "fixed" and scene.get("fixedHour") is not None:
        badge_items.append(f'<span class="gallery-badge">{esc(sc["fixed_time"].format(hour=format_hour(scene["fixedHour"])))}</span>')
    if web_url:
        badge_items.append(f'<span class="gallery-badge">{esc(c["in_browser"])}</span>')
    dl = scene.get("download")
    if dl:
        dl_min = scene_min_app_display(dl)
        dl_meta = " · ".join([
            dl["contentVersion"],
            format_size_short(dl["byteCount"], locale),
            ec["minimum"].format(version=dl_min).replace("Locus ", "Locus\u00a0"),
        ])
        license_link = (f'<a class="gallery-example-license" href="{locale_url("/asset-rights/#example-license", locale)}">'
                        f'{esc(ec["license"])}</a>')
        download_section = (
            f'<section class="gallery-example" data-gallery-example="{esc(scene["exampleID"])}" aria-labelledby="example-files">'
            f'<h2 class="gallery-example-heading" id="example-files">{esc(sc["download_heading"])}</h2>'
            f'<ul class="gallery-example-files"><li><a class="gallery-example-file" href="{esc(dl["url"])}" download="{esc(dl["fileName"])}">'
            f'<span class="gallery-example-name">{esc(sc["download_label"])}</span>'
            f'<span class="gallery-example-meta">{esc(dl_meta)}</span>{DOWNLOAD_ICON}</a></li></ul>'
            f'<p class="gallery-example-note">{esc(sc["download_note"])}</p>'
            f'{license_link}</section>'
        )
    else:
        download_section = ""
    hero = f'<figure class="gallery-detail-media">{image_markup(scene["image"], scene["title"], "eager", "gallery-detail-image")}</figure>' if scene.get("image") else ''
    return_options = [{"id": item["id"],
                       "url": locale_url("/gallery/scene-series/" + quote(item["id"]) + "/", locale),
                       "label": SERIES_BACK_COPY[locale].format(title=item["title"])} for item in series]
    return_data = esc(json.dumps(return_options, ensure_ascii=False))
    web_cta = (f'<a class="gallery-web-cta" href="{esc(web_url)}" target="_blank" rel="noopener noreferrer">'
               f'{esc(c["try_web"])} <span aria-hidden="true">↗</span></a>' if web_url else '')
    body = (f'<div class="gallery-detail">{hero}<section class="gallery-detail-copy">'
            f'<p class="kicker">{esc(sc["scene"])}</p><h1>{esc(scene["title"])}</h1>'
            f'<p>{esc(scene.get("description", ""))}</p>'
            f'<div class="gallery-meta">{"".join(badge_items)}</div>'
            f'{pair_markup}{membership_markup}'
            f'<p>{esc(c["available"].format(version=app_version))}</p>'
            f'<div class="gallery-actions"><a class="gallery-cta" href="{APP_STORE}">{esc(c["get_app"])}</a>{web_cta}</div>'
            f'<a class="gallery-back" data-gallery-back data-gallery-return-options="{return_data}" href="{locale_url("/gallery/#scenes", locale)}">← {esc(sc["back_scenes"])}</a>'
            f'{download_section}</section></div>')
    return document(locale, f'{scene["title"]} — {sc["scenes"]} — Locus', scene.get("description", ""), f'/gallery/scene/{quote(scene["slug"])}/', body)


def scene_series_page(item: dict, scenes: list[dict], locale: str, web_places: dict | None = None) -> str:
    sc = SCENE_COPY[locale]
    by_id = {s["id"]: s for s in scenes}
    members = [by_id[mid] for mid in item.get("members", []) if mid in by_id]
    cover_img = next((m["image"] for m in members if m.get("image")), None)
    hero = f'<figure class="gallery-detail-media">{image_markup(cover_img, item["title"], "eager")}</figure>' if cover_img else ''
    cards = "".join(scene_card(m, locale, return_series=item["id"],
                               has_web=bool(web_url_for(web_places, "scenes", m["slug"]))) for m in members)
    body = (f'<div class="gallery-detail"><section class="gallery-detail-copy">'
            f'<p class="kicker">{esc(sc["scene_series"])}</p><h1>{esc(item["title"])}</h1>'
            f'<p>{esc(item.get("description", sc["scene_intro"]))}</p>'
            f'<a class="gallery-back" href="{locale_url("/gallery/#scenes", locale)}">← {esc(sc["back_scenes"])}</a>'
            f'</section>{hero}</div>'
            f'<section class="gallery-series-members"><div class="gallery-section-heading"><h2>{esc(sc["members"])}</h2></div>'
            f'<div class="gallery-grid">{cards}</div></section>')
    return document(locale, f'{item["title"]} — {sc["scene_series"]} — Locus', item.get("description", sc["scene_intro"]), f'/gallery/scene-series/{quote(item["id"])}/', body)


def gallery_page(manifest: dict, locale: str, examples: dict | None = None,
                 scenes_manifest: dict | None = None, web_places: dict | None = None) -> str:
    c = COPY[locale]
    e = EXAMPLE_COPY[locale]
    sc = SCENE_COPY[locale]
    web_data = load_web_places() if web_places is None else web_places
    web_place_ids = set(web_data.get("places", {}))
    web_scene_slugs = set(web_data.get("scenes", {}))
    by_place, extras = place_examples.match(manifest, examples or place_examples.empty_manifest())
    places = [localize(place, locale) for place in manifest["places"]]
    series = [localize(item, locale) for item in manifest.get("series", [])]
    recent_order = {place["id"]: index for index, place in enumerate(newest_first(places))}
    groups = eligible_series(places, series)
    source_series = {item["id"]: item for item in manifest.get("series", [])}
    member_series = {member["id"]: [] for group in groups for member in group["members"]}
    for group in groups:
        source = source_series[group["series"]["id"]]
        titles = list(dict.fromkeys([source["title"], group["series"]["title"],
                     *(value["title"] for value in source.get("localizations", {}).values()
                       if value.get("title"))]))
        for member in group["members"]:
            member_series[member["id"]].extend(titles)
    cards = []
    for collection in collection_order(places, series):
        if collection["kind"] == "series":
            cards.append(series_card(collection["series"], collection["members"], collection["type"], locale))
            cards.extend(place_card(member, locale, member_series.get(member["id"]), recent_order[member["id"]],
                                    has_example=member["id"] in by_place, has_web=member["id"] in web_place_ids)
                         for member in collection["members"])
        else:
            place = collection["place"]
            cards.append(place_card(place, locale, member_series.get(place["id"]), recent_order[place["id"]],
                                    has_example=place["id"] in by_place, has_web=place["id"] in web_place_ids))
    example_filter = (f'<button class="gallery-filter" type="button" data-gallery-filter="example" data-value="true">{esc(e["filter"])}</button>'
                      if by_place or extras else '')
    web_filter = (f'<button class="gallery-filter" type="button" data-gallery-filter="web" data-value="true">{esc(c["in_browser"])}</button>'
                  if web_place_ids or web_scene_slugs else '')
    extra_section = ''
    if extras:
        extra_cards = ''.join(extra_example_card(example, locale)
                              for example in sorted(extras, key=lambda item: item["title"].casefold()))
        extra_section = (f'<section class="gallery-section gallery-more-examples" data-gallery-more-examples hidden '
                         f'aria-labelledby="more-examples-heading"><div class="gallery-section-heading"><h2 id="more-examples-heading">'
                         f'{esc(e["more"])}</h2></div><div class="gallery-example-grid">{extra_cards}</div></section>')
    scenes_tab = ''
    scenes_section = ''
    if scenes_manifest and scenes_manifest.get("scenes"):
        scenes_tab = f'<button type="button" data-gallery-mode data-value="scene">{esc(sc["scenes"])}</button>'
        localized_scenes = [localize(item, locale) for item in scenes_manifest["scenes"]]
        scene_by_id = {item["id"]: item for item in localized_scenes}
        scene_series_list = [localize(item, locale) for item in scenes_manifest.get("series", [])]
        source_scene_series = {item["id"]: item for item in scenes_manifest.get("series", [])}
        scene_member_series = {item["id"]: [] for item in localized_scenes}
        s_cards = []
        for item in scene_series_list:
            members = [scene_by_id[mid] for mid in item.get("members", []) if mid in scene_by_id]
            if not members:
                continue
            src_s = source_scene_series[item["id"]]
            st = list(dict.fromkeys([src_s["title"], item["title"],
                      *(v["title"] for v in src_s.get("localizations", {}).values() if v.get("title"))]))
            for m in members:
                scene_member_series[m["id"]].extend(st)
            s_cards.append(scene_series_card(item, members, locale))
        for s_item in localized_scenes:
            s_cards.append(scene_card(s_item, locale, scene_member_series.get(s_item["id"]),
                                      has_web=s_item["slug"] in web_scene_slugs))
        scenes_links = (f'<div class="gallery-membership">'
                        f'<a href="{locale_url("/scenes/", locale)}">{esc(sc["guide_link"])}</a>'
                        f'<a href="{locale_url("/make-a-scene/", locale)}">{esc(sc["create_link"])}</a>'
                        f'</div>')
        scenes_section = (
            f'<section class="gallery-section" id="scenes" data-gallery-scenes hidden aria-labelledby="scenes-heading">'
            f'<div class="gallery-section-heading"><h2 id="scenes-heading">{esc(sc["scenes"])}</h2>'
            f'<p data-gallery-scenes-status data-gallery-count="{esc(sc["scene_count"])}" aria-live="polite"></p></div>'
            f'<p style="color:var(--muted);margin:0 0 1rem;max-width:680px">{esc(sc["scene_intro"])}</p>'
            f'{scenes_links}'
            f'<div class="gallery-grid">{"".join(s_cards)}</div>'
            f'</section>'
        )
    body = f'''<div class="gallery-page" data-gallery><header class="gallery-header"><p class="kicker">{esc(c["eyebrow"])}</p><h1>{esc(c["title"])}</h1><p>{esc(c["intro"])}</p><nav class="gallery-mode-tabs" aria-label="{esc(c["filters"])}"><button type="button" data-gallery-mode data-value="all">{esc(c["all_places"])}</button><button type="button" data-gallery-mode data-value="view">{esc(c["views"])}</button><button type="button" data-gallery-mode data-value="room">{esc(c["rooms"])}</button>{scenes_tab}</nav></header><div class="gallery-filters" data-gallery-filters aria-label="{esc(c["filters"])}"><label class="gallery-search-label">{esc(c["search"])}<input data-gallery-search type="search" placeholder="{esc(c["search_hint"])}" autocomplete="off"></label><div class="gallery-filter-group"><button class="gallery-filter" type="button" data-gallery-filter="access" data-value="all">{esc(c["all_access"])}</button><button class="gallery-filter" type="button" data-gallery-filter="access" data-value="free">{esc(c["free"])}</button><button class="gallery-filter" type="button" data-gallery-filter="access" data-value="supporter">{esc(c["supporter"])}</button></div><div class="gallery-filter-group"><button class="gallery-filter" type="button" data-gallery-filter="animated" data-value="true">{esc(c["animated"])}</button><button class="gallery-filter" type="button" data-gallery-filter="sound" data-value="true">{esc(c["sound"])}</button>{example_filter}{web_filter}</div><button class="gallery-reset" type="button" data-gallery-reset>{esc(c["reset"])}</button></div><section class="gallery-section" data-gallery-places aria-labelledby="places-heading"><div class="gallery-section-heading"><h2 id="places-heading">{esc(c["places"])}</h2><p data-gallery-status data-gallery-count="{esc(c["count"])}" aria-live="polite"></p></div><div class="gallery-grid">{"".join(cards)}</div><div class="gallery-empty" data-gallery-empty hidden><h2>{esc(c["empty_title"])}</h2><p>{esc(c["empty_copy"])}</p><button class="gallery-reset" type="button" data-gallery-reset>{esc(c["reset"])}</button></div></section>{scenes_section}{extra_section}</div>'''
    return document(locale, f'{c["gallery"]} — Locus', c["intro"], '/gallery/', body)


def same_gallery_image(left: dict, right: dict) -> bool:
    """Compare Gallery image references without mutating the native-photo registry."""
    return bool(
        left.get("url") and left.get("url") == right.get("url")
        or left.get("sha256") and left.get("sha256") == right.get("sha256")
    )


def display_album(place: dict, locale: str) -> list[dict]:
    """Return the localized cover plus the selected native captures for a Place page."""
    copy = DISPLAY_ALBUM_COPY[locale]
    cover = {key: value for key, value in place["image"].items() if key != "captureKind"}
    cover.update(caption=copy["cover"], isCover=True)
    native = [
        {**photo, "caption": COPY[locale]["photos"], "isCover": False}
        for photo in place.get("photos", [])
        if not same_gallery_image(cover, photo)
    ]
    return [cover, *native]


def photo_gallery(place: dict, locale: str) -> str:
    photos = display_album(place, locale)
    c = COPY[locale]
    first = photos[0]
    photo_data = json.dumps(photos, ensure_ascii=False).replace('</', '<\\/')
    def label(photo: dict, index: int) -> str:
        if photo.get("isCover"):
            return photo["caption"]
        return PHOTO_LABELS[locale].get(photo.get("label"), c["photo_counter"].format(current=index + 1, total=len(photos)))
    def thumb(photo: dict, index: int) -> str:
        caption = label(photo, index)
        alt = f'{place["title"]} — {caption}'
        return (f'<button type="button" class="gallery-photo-thumb" data-gallery-photo-thumb data-index="{index}" '
                f'aria-label="{esc(caption)}">{image_markup(photo, alt, css_class="gallery-photo-thumb-image")}</button>')
    thumbs = ''.join(thumb(photo, index) for index, photo in enumerate(photos))
    return f'''<section class="gallery-photo-gallery" data-gallery-photos data-photos="{esc(photo_data)}">
<figure class="gallery-detail-media"><button type="button" class="gallery-photo-main" data-gallery-photo-open data-template="{esc(c["open_photo"])}" aria-haspopup="dialog" aria-label="{esc(c["open_photo"].format(current=1, total=len(photos)))}">{image_markup(first, f'{place["title"]} — {first["caption"]}', "eager", "gallery-detail-image")}</button><figcaption data-gallery-photo-caption>{esc(first["caption"])}</figcaption></figure>
<div class="gallery-photo-strip" aria-label="{esc(DISPLAY_ALBUM_COPY[locale]["strip"])}">{thumbs}</div>
<dialog class="gallery-photo-dialog" data-gallery-photo-dialog aria-label="{esc(place["title"])}"><button type="button" class="gallery-photo-close" data-gallery-photo-close aria-label="{esc(c["close_photo"])}">×</button><button type="button" class="gallery-photo-nav previous" data-gallery-photo-previous aria-label="{esc(c["previous_photo"])}">←</button><img data-gallery-photo-dialog-image src="{esc(first["url"])}" width="{int(first["width"])}" height="{int(first["height"])}" alt="{esc(place["title"])} — {esc(first["caption"])}"><button type="button" class="gallery-photo-nav next" data-gallery-photo-next aria-label="{esc(c["next_photo"])}">→</button><p class="gallery-photo-dialog-caption" data-gallery-photo-dialog-caption>{esc(first["caption"])}</p><p data-gallery-photo-counter data-template="{esc(c["photo_counter"])}">{esc(c["photo_counter"].format(current=1, total=len(photos)))}</p></dialog>
</section>'''


def place_page(place: dict, manifest: dict, locale: str, example: dict | None = None,
               web_places: dict | None = None) -> str:
    c = COPY[locale]
    description = place.get("description", "")
    web_url = None if place.get("previewRelease") else web_url_for(web_places, "places", place["id"])
    meta = badges(place, c, locale, has_web=bool(web_url))
    version = manifest.get("appVersion", "")
    series = [localize(item, locale) for item in manifest.get("series", []) if place["id"] in item.get("members", [])]
    memberships = ''.join(
        f'<a href="{locale_url("/gallery/series/" + quote(item["id"]) + "/", locale)}">{esc(item["title"])}</a>'
        for item in series)
    membership_markup = f'<div class="gallery-membership"><span>{esc(SERIES_COPY[locale])}</span>{memberships}</div>' if memberships else ''
    return_options = [{"id": item["id"],
                       "url": locale_url("/gallery/series/" + quote(item["id"]) + "/", locale),
                       "label": SERIES_BACK_COPY[locale].format(title=item["title"])} for item in series]
    return_data = esc(json.dumps(return_options, ensure_ascii=False))
    availability = (RELEASE_PREVIEW_COPY[locale]["available"].format(version=place["previewRelease"])
                    if place.get("previewRelease") else c["available"].format(version=version))
    cta_parts = []
    if not place.get("previewRelease"):
        cta_parts.append(f'<a class="gallery-cta" href="{APP_STORE}">{esc(c["get_app"])}</a>')
    if web_url:
        cta_parts.append(f'<a class="gallery-web-cta" href="{esc(web_url)}" target="_blank" rel="noopener noreferrer">{esc(c["try_web"])} <span aria-hidden="true">↗</span></a>')
    actions = f'<div class="gallery-actions">{"".join(cta_parts)}</div>' if cta_parts else ''
    body = f'''<div class="gallery-detail">{photo_gallery(place, locale)}<section class="gallery-detail-copy"><p class="kicker">{esc(c[place["type"]])}</p><h1>{esc(place["title"])}</h1><p>{esc(description)}</p><div class="gallery-meta">{meta}</div>{membership_markup}<p>{esc(availability)}</p>{actions}<a class="gallery-back" data-gallery-back data-gallery-return-options="{return_data}" href="{locale_url("/gallery/", locale)}">← {esc(c["back"])}</a>{example_markup(example, locale) if example else withheld_markup(place, manifest, locale)}</section></div>{credits_markup(place, locale)}'''
    return document(locale, f'{place["title"]} — {c["gallery"]} — Locus', description, f'/gallery/place/{quote(place["slug"])}/', body)


def series_page(item: dict, places: list[dict], locale: str, web_places: dict | None = None) -> str:
    c = COPY[locale]
    web_data = load_web_places() if web_places is None else web_places
    web_place_ids = set(web_data.get("places", {}))
    members = newest_first([place for place in places if place["id"] in item.get("members", [])])
    image = series_image(item, places)
    hero = f'<figure class="gallery-detail-media">{image_markup(image, item["title"], "eager")}</figure>' if image else ''
    body = f'''<div class="gallery-detail"><section class="gallery-detail-copy"><p class="kicker">{esc(c["series"])}</p><h1>{esc(item["title"])}</h1><p>{esc(item.get("description", c["series_intro"]))}</p><a class="gallery-back" href="{locale_url("/gallery/", locale)}">← {esc(c["back"])}</a></section>{hero}</div><section class="gallery-series-members"><div class="gallery-section-heading"><h2>{esc(c["members"])}</h2></div><div class="gallery-grid">{"".join(place_card(place, locale, return_series=item["id"], has_web=place["id"] in web_place_ids) for place in members)}</div></section>'''
    return document(locale, f'{item["title"]} — {c["series"]} — Locus', item.get("description", c["series_intro"]), f'/gallery/series/{quote(item["id"])}/', body)


def add_sitemap_urls(output: Path, paths: list[str]) -> None:
    sitemap = output / 'sitemap.xml'
    tree = ET.parse(sitemap)
    root = tree.getroot()
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    known = {node.findtext(f'{namespace}loc') for node in root.findall(f'{namespace}url')}
    for path in paths:
        for locale in LOCALES:
            url = public_url(path, locale)
            if url not in known:
                node = ET.SubElement(root, f'{namespace}url')
                ET.SubElement(node, f'{namespace}loc').text = url
                known.add(url)
    ET.register_namespace('', 'http://www.sitemaps.org/schemas/sitemap/0.9')
    tree.write(sitemap, encoding='utf-8', xml_declaration=True)


def build(root: Path, output: Path, catalogs: dict | None = None, translator=None) -> None:
    source = root / 'data' / 'gallery.json'
    if not source.is_file():
        return
    manifest = json.loads(source.read_text(encoding='utf-8'))
    if manifest.get('formatVersion') != 1:
        raise ValueError('gallery.json must use formatVersion 1')
    examples = place_examples.load(root / 'data' / 'place-examples.json')
    web_places = load_web_places(root / 'data' / 'web-places.json')
    scenes_source = root / 'data' / 'gallery-scenes.json'
    scenes_manifest = json.loads(scenes_source.read_text(encoding='utf-8')) if scenes_source.is_file() else None
    by_place, _extras = place_examples.match(manifest, examples)
    places_by_id = {place['id']: place for place in manifest['places']}
    paths = ['/gallery/']
    for locale in LOCALES:
        (output / ('' if locale == 'en' else locale) / 'gallery' / 'index.html').parent.mkdir(parents=True, exist_ok=True)
        page = gallery_page(manifest, locale, examples, scenes_manifest, web_places)
        if translator:
            page = translator(page, Path('gallery/index.html'), locale, catalogs[locale])
        (output / ('' if locale == 'en' else locale) / 'gallery' / 'index.html').write_text(page, encoding='utf-8')
        places = [localize(place, locale) for place in manifest['places']]
        for place in places:
            path = f'/gallery/place/{quote(place["slug"])}/'
            target = output / ('' if locale == 'en' else locale) / 'gallery' / 'place' / place['slug'] / 'index.html'
            target.parent.mkdir(parents=True, exist_ok=True)
            page = place_page(place, manifest, locale, by_place.get(place['id']), web_places)
            if translator:
                page = translator(page, Path('gallery/place') / place['slug'] / 'index.html', locale, catalogs[locale])
            target.write_text(page, encoding='utf-8')
            if locale == 'en': paths.append(path)
        for item in [localize(series, locale) for series in manifest.get('series', [])]:
            path = f'/gallery/series/{quote(item["id"])}/'
            target = output / ('' if locale == 'en' else locale) / 'gallery' / 'series' / item['id'] / 'index.html'
            target.parent.mkdir(parents=True, exist_ok=True)
            page = series_page(item, places, locale, web_places)
            if translator:
                page = translator(page, Path('gallery/series') / item['id'] / 'index.html', locale, catalogs[locale])
            target.write_text(page, encoding='utf-8')
            if locale == 'en': paths.append(path)
        if scenes_manifest and scenes_manifest.get('scenes'):
            localized_scenes = [localize(scene, locale) for scene in scenes_manifest['scenes']]
            for scene in localized_scenes:
                path = f'/gallery/scene/{quote(scene["slug"])}/'
                target = output / ('' if locale == 'en' else locale) / 'gallery' / 'scene' / scene['slug'] / 'index.html'
                target.parent.mkdir(parents=True, exist_ok=True)
                page = scene_page(scene, places_by_id, scenes_manifest, locale, manifest.get("appVersion", "2.0.0"), web_places)
                if translator:
                    page = translator(page, Path('gallery/scene') / scene['slug'] / 'index.html', locale, catalogs[locale])
                target.write_text(page, encoding='utf-8')
                if locale == 'en': paths.append(path)
            for item in [localize(sr, locale) for sr in scenes_manifest.get('series', [])]:
                path = f'/gallery/scene-series/{quote(item["id"])}/'
                target = output / ('' if locale == 'en' else locale) / 'gallery' / 'scene-series' / item['id'] / 'index.html'
                target.parent.mkdir(parents=True, exist_ok=True)
                page = scene_series_page(item, localized_scenes, locale, web_places)
                if translator:
                    page = translator(page, Path('gallery/scene-series') / item['id'] / 'index.html', locale, catalogs[locale])
                target.write_text(page, encoding='utf-8')
                if locale == 'en': paths.append(path)
    add_sitemap_urls(output, paths)
