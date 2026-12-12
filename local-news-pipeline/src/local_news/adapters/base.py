# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Adapter base class + registry. Concrete adapters implement the two methods."""
from __future__ import annotations

import abc
from datetime import date, datetime

from local_news.pipeline.schemas import Document


class UnsupportedPlatformError(Exception):
    """Platform not yet implemented; caller skips the city gracefully."""


class Adapter(abc.ABC):
    platform: str = "generic"

    def __init__(self, source_url: str | None) -> None:
        self.source_url = (source_url or "").rstrip("/")

    @abc.abstractmethod
    def list_new_documents(self, since: datetime) -> list[Document]:
        """Return public records newer than `since`."""

    @abc.abstractmethod
    def fetch(self, document: Document) -> bytes:
        """Download the document bytes (PDF or HTML)."""

    def meeting_date_from_title(self, title: str) -> date | None:
        return None

    def document_date(self, raw: bytes, row_date: date | None = None) -> date | None:
        """The date the document itself states, when the adapter can read it.

        Portals often stamp a row with when the file was uploaded, which can trail
        the record's own date by days. Returning a date here overrides the row's
        date in ingest(), before the hash is taken.
        """
        return None


def get_adapter(platform: str | None, source_url: str | None) -> Adapter:
    from local_news.adapters.az_goodyear import AzGoodyearAdapter
    from local_news.adapters.az_tempe import AzTempeAdapter
    from local_news.adapters.az_phoenix import AzPhoenixAdapter
    from local_news.adapters.az_chandler import AzChandlerAdapter
    from local_news.adapters.az_apachejunction import AzApacheJunctionAdapter
    from local_news.adapters.az_buckeye import AzBuckeyeAdapter
    from local_news.adapters.az_bullheadcity import AzBullheadCityAdapter
    from local_news.adapters.az_flagstaff import AzFlagstaffAdapter
    from local_news.adapters.az_coolidge import AzCoolidgeAdapter
    from local_news.adapters.az_litchfieldpark import AzLitchfieldParkAdapter
    from local_news.adapters.az_maricopa import AzMaricopaAdapter
    from local_news.adapters.az_marana import AzMaranaAdapter
    from local_news.adapters.az_elmirage import AzElMirageAdapter
    from local_news.adapters.az_douglas import AzDouglasAdapter
    from local_news.adapters.az_orovalley import AzOroValleyAdapter
    from local_news.adapters.az_paradisevalley import AzParadiseValleyAdapter
    from local_news.adapters.az_sanluis import AzSanLuisAdapter
    from local_news.adapters.az_wickenburg import AzWickenburgAdapter
    from local_news.adapters.az_globe import AzGlobeAdapter
    from local_news.adapters.az_chinovalley import AzChinoValleyAdapter
    from local_news.adapters.az_holbrook import AzHolbrookAdapter
    from local_news.adapters.az_kearny import AzKearnyAdapter
    from local_news.adapters.az_wellton import AzWelltonAdapter
    from local_news.adapters.az_taylor import AzTaylorAdapter
    from local_news.adapters.az_willcox import AzWillcoxAdapter
    from local_news.adapters.az_springerville import AzSpringervilleAdapter
    from local_news.adapters.az_somerton import AzSomertonAdapter
    from local_news.adapters.az_kingman import AzKingmanAdapter
    from local_news.adapters.az_jerome import AzJeromeAdapter
    from local_news.adapters.az_miami import AzMiamiAdapter
    from local_news.adapters.az_gilabend import AzGilabendAdapter
    from local_news.adapters.az_fredonia import AzFredoniaAdapter
    from local_news.adapters.az_southtucson import AzSouthTucsonAdapter
    from local_news.adapters.az_williams import AzWilliamsAdapter
    from local_news.adapters.az_superior import AzSuperiorAdapter
    from local_news.adapters.az_tombstone import AzTombstoneAdapter
    from local_news.adapters.az_quartzsite import AzQuartzsiteAdapter
    from local_news.adapters.az_mammoth import AzMammothAdapter
    from local_news.adapters.az_starvalley import AzStarValleyAdapter
    from local_news.adapters.az_snowflake import AzSnowflakeAdapter
    from local_news.adapters.az_cavecreek import AzCaveCreekAdapter
    from local_news.adapters.az_florence import AzFlorenceAdapter
    from local_news.adapters.az_tucson import AzTucsonAdapter
    from local_news.adapters.az_prescottvalley import AzPrescottValleyAdapter
    from local_news.adapters.az_safford import AzSaffordAdapter
    from local_news.adapters.az_benson import AzBensonAdapter
    from local_news.adapters.az_queencreek import AzQueenCreekAdapter
    from local_news.adapters.az_sahuarita import AzSahuaritaAdapter
    from local_news.adapters.az_cottonwood import AzCottonwoodAdapter
    from local_news.adapters.az_prescott import AzPrescottAdapter
    from local_news.adapters.az_surprise import AzSurpriseAdapter
    from local_news.adapters.az_tolleson import AzTollesonAdapter
    from local_news.adapters.az_avondale import AzAvondaleAdapter
    from local_news.adapters.az_fountainhills import AzFountainHillsAdapter
    from local_news.adapters.az_page import AzPageAdapter
    from local_news.adapters.az_campverde import AzCampVerdeAdapter
    from local_news.adapters.az_tusayan import AzTusayanAdapter
    from local_news.adapters.az_winslow import AzWinslowAdapter
    from local_news.adapters.az_deweyhumboldt import AzDeweyHumboldtAdapter
    from local_news.adapters.az_stjohns import AzStJohnsAdapter
    from local_news.adapters.az_eagar import AzEagarAdapter
    from local_news.adapters.az_parker import AzParkerAdapter
    from local_news.adapters.az_hayden import AzHaydenAdapter
    from local_news.adapters.az_clifton import AzCliftonAdapter
    from local_news.adapters.az_youngtown import AzYoungtownAdapter
    from local_news.adapters.az_huachucacity import AzHuachucaCityAdapter
    from local_news.adapters.az_duncan import AzDuncanAdapter
    from local_news.adapters.az_patagonia import AzPatagoniaAdapter
    from local_news.adapters.az_pima import AzPimaAdapter
    from local_news.adapters.az_coloradocity import AzColoradoCityAdapter
    from local_news.adapters.az_sierravista import AzSierraVistaAdapter
    from local_news.adapters.az_sedona import AzSedonaAdapter
    from local_news.adapters.az_thatcher import AzThatcherAdapter
    from local_news.adapters.az_winkelman import AzWinkelmanAdapter
    from local_news.adapters.az_clarkdale import AzClarkdaleAdapter
    from local_news.adapters.az_eloy import AzEloyAdapter
    from local_news.adapters.az_bisbee import AzBisbeeAdapter
    from local_news.adapters.az_nogales import AzNogalesAdapter
    from local_news.adapters.az_showlow import AzShowLowAdapter
    from local_news.adapters.az_casagrande import AzCasaGrandeAdapter
    from local_news.adapters.az_gilbert import AzGilbertAdapter
    from local_news.adapters.az_glendale import AzGlendaleAdapter
    from local_news.adapters.az_scottsdale import AzScottsdaleAdapter
    from local_news.adapters.az_peoria import AzPeoriaAdapter
    from local_news.adapters.az_yuma import AzYumaAdapter
    from local_news.adapters.az_pinetoplakeside import AzPinetopLakesideAdapter
    from local_news.adapters.az_lakehavasu import AzLakeHavasuAdapter
    from local_news.adapters.az_carefree import AzCarefreeAdapter
    from local_news.adapters.az_payson import AzPaysonAdapter
    from local_news.adapters.az_mesa import AzMesaAdapter
    from local_news.adapters.az_navajonation import AzNavajoNationAdapter
    from local_news.adapters.az_guadalupe import AzGuadalupeAdapter

    if (platform or "").lower() == "mesa":
        return AzMesaAdapter(source_url)
    if (platform or "").lower() == "navajo-nation":
        return AzNavajoNationAdapter(source_url)
    if (platform or "").lower() == "guadalupe":
        return AzGuadalupeAdapter(source_url)
    if (platform or "").lower() == "payson":
        return AzPaysonAdapter(source_url)
    if (platform or "").lower() == "carefree":
        return AzCarefreeAdapter(source_url)
    if (platform or "").lower() == "lake-havasu-city":
        return AzLakeHavasuAdapter(source_url)
    if (platform or "").lower() == "pinetop-lakeside":
        return AzPinetopLakesideAdapter(source_url)
    if (platform or "").lower() == "yuma":
        return AzYumaAdapter(source_url)
    if (platform or "").lower() == "peoria":
        return AzPeoriaAdapter(source_url)
    if (platform or "").lower() == "legistar":
        return AzPhoenixAdapter(source_url)
    if (platform or "").lower() == "destiny":
        return AzGoodyearAdapter(source_url)
    if (platform or "").lower() == "hyland":
        return AzTempeAdapter(source_url)
    if (platform or "").lower() == "chandler":
        return AzChandlerAdapter(source_url)
    if (platform or "").lower() == "apachejunction":
        return AzApacheJunctionAdapter(source_url)
    if (platform or "").lower() == "buckeye":
        return AzBuckeyeAdapter(source_url)
    if (platform or "").lower() == "bullhead-city":
        return AzBullheadCityAdapter(source_url)
    if (platform or "").lower() == "flagstaff":
        return AzFlagstaffAdapter(source_url)
    if (platform or "").lower() == "coolidge":
        return AzCoolidgeAdapter(source_url)
    if (platform or "").lower() == "maricopa":
        return AzMaricopaAdapter(source_url)
    if (platform or "").lower() == "marana":
        return AzMaranaAdapter(source_url)
    if (platform or "").lower() == "oro-valley":
        return AzOroValleyAdapter(source_url)
    if (platform or "").lower() == "el-mirage":
        return AzElMirageAdapter(source_url)
    if (platform or "").lower() == "safford":
        return AzSaffordAdapter(source_url)
    if (platform or "").lower() == "prescott-valley":
        return AzPrescottValleyAdapter(source_url)
    if (platform or "").lower() == "douglas":
        return AzDouglasAdapter(source_url)
    if (platform or "").lower() == "san-luis":
        return AzSanLuisAdapter(source_url)
    if (platform or "").lower() == "wickenburg":
        return AzWickenburgAdapter(source_url)
    if (platform or "").lower() == "globe":
        return AzGlobeAdapter(source_url)
    if (platform or "").lower() == "chinovalley":
        return AzChinoValleyAdapter(source_url)
    if (platform or "").lower() == "holbrook":
        return AzHolbrookAdapter(source_url)
    if (platform or "").lower() == "kearny":
        return AzKearnyAdapter(source_url)
    if (platform or "").lower() == "wellton":
        return AzWelltonAdapter(source_url)
    if (platform or "").lower() == "taylor":
        return AzTaylorAdapter(source_url)
    if (platform or "").lower() == "willcox":
        return AzWillcoxAdapter(source_url)
    if (platform or "").lower() == "springerville":
        return AzSpringervilleAdapter(source_url)
    if (platform or "").lower() == "somerton":
        return AzSomertonAdapter(source_url)
    if (platform or "").lower() == "kingman":
        return AzKingmanAdapter(source_url)
    if (platform or "").lower() == "jerome":
        return AzJeromeAdapter(source_url)
    if (platform or "").lower() == "miami":
        return AzMiamiAdapter(source_url)
    if (platform or "").lower() == "gila-bend":
        return AzGilabendAdapter(source_url)
    if (platform or "").lower() == "fredonia":
        return AzFredoniaAdapter(source_url)
    if (platform or "").lower() == "south-tucson":
        return AzSouthTucsonAdapter(source_url)
    if (platform or "").lower() == "williams":
        return AzWilliamsAdapter(source_url)
    if (platform or "").lower() == "superior":
        return AzSuperiorAdapter(source_url)
    if (platform or "").lower() == "tombstone":
        return AzTombstoneAdapter(source_url)
    if (platform or "").lower() == "quartzsite":
        return AzQuartzsiteAdapter(source_url)
    if (platform or "").lower() == "mammoth":
        return AzMammothAdapter(source_url)
    if (platform or "").lower() in ("star-valley", "starvalley"):
        return AzStarValleyAdapter(source_url)
    if (platform or "").lower() == "snowflake":
        return AzSnowflakeAdapter(source_url)
    if (platform or "").lower() in ("cave-creek", "cavecreek"):
        return AzCaveCreekAdapter(source_url)
    if (platform or "").lower() == "florence":
        return AzFlorenceAdapter(source_url)
    if (platform or "").lower() == "tucson":
        return AzTucsonAdapter(source_url)
    if (platform or "").lower() == "paradise-valley":
        return AzParadiseValleyAdapter(source_url)
    if (platform or "").lower() == "benson":
        return AzBensonAdapter(source_url)
    if (platform or "").lower() == "queen-creek":
        return AzQueenCreekAdapter(source_url)
    if (platform or "").lower() == "sahuarita":
        return AzSahuaritaAdapter(source_url)
    if (platform or "").lower() == "cottonwood":
        return AzCottonwoodAdapter(source_url)
    if (platform or "").lower() == "prescott":
        return AzPrescottAdapter(source_url)
    if (platform or "").lower() == "surprise":
        return AzSurpriseAdapter(source_url)
    if (platform or "").lower() == "winkelman":
        return AzWinkelmanAdapter(source_url)
    if (platform or "").lower() == "thatcher":
        return AzThatcherAdapter(source_url)
    if (platform or "").lower() == "sedona":
        return AzSedonaAdapter(source_url)
    if (platform or "").lower() == "sierra-vista":
        return AzSierraVistaAdapter(source_url)
    if (platform or "").lower() == "colorado-city":
        return AzColoradoCityAdapter(source_url)
    if (platform or "").lower() == "pima":
        return AzPimaAdapter(source_url)
    if (platform or "").lower() == "patagonia":
        return AzPatagoniaAdapter(source_url)
    if (platform or "").lower() == "duncan":
        return AzDuncanAdapter(source_url)
    if (platform or "").lower() == "huachuca-city":
        return AzHuachucaCityAdapter(source_url)
    if (platform or "").lower() == "youngtown":
        return AzYoungtownAdapter(source_url)
    if (platform or "").lower() == "clifton":
        return AzCliftonAdapter(source_url)
    if (platform or "").lower() == "hayden":
        return AzHaydenAdapter(source_url)
    if (platform or "").lower() == "parker":
        return AzParkerAdapter(source_url)
    if (platform or "").lower() == "eagar":
        return AzEagarAdapter(source_url)
    if (platform or "").lower() == "st-johns":
        return AzStJohnsAdapter(source_url)
    if (platform or "").lower() == "dewey-humboldt":
        return AzDeweyHumboldtAdapter(source_url)
    if (platform or "").lower() == "winslow":
        return AzWinslowAdapter(source_url)
    if (platform or "").lower() == "tusayan":
        return AzTusayanAdapter(source_url)
    if (platform or "").lower() == "camp-verde":
        return AzCampVerdeAdapter(source_url)
    if (platform or "").lower() == "page":
        return AzPageAdapter(source_url)
    if (platform or "").lower() == "fountain-hills":
        return AzFountainHillsAdapter(source_url)
    if (platform or "").lower() == "avondale":
        return AzAvondaleAdapter(source_url)
    if (platform or "").lower() == "bisbee":
        return AzBisbeeAdapter(source_url)
    if (platform or "").lower() == "nogales":
        return AzNogalesAdapter(source_url)
    if (platform or "").lower() == "show-low":
        return AzShowLowAdapter(source_url)
    if (platform or "").lower() == "eloy":
        return AzEloyAdapter(source_url)
    if (platform or "").lower() == "clarkdale":
        return AzClarkdaleAdapter(source_url)
    if (platform or "").lower() == "litchfield-park":
        return AzLitchfieldParkAdapter(source_url)
    if (platform or "").lower() == "tolleson":
        return AzTollesonAdapter(source_url)
    if (platform or "").lower() == "casa-grande":
        return AzCasaGrandeAdapter(source_url)
    if (platform or "").lower() == "gilbert":
        return AzGilbertAdapter(source_url)
    if (platform or "").lower() == "glendale":
        return AzGlendaleAdapter(source_url)
    if (platform or "").lower() == "scottsdale":
        return AzScottsdaleAdapter(source_url)
    raise UnsupportedPlatformError(f"Unsupported platform: {platform!r}")
    # Unknown/None platform: skip gracefully instead of crashing the whole
    # all-cities run (the other 87 needs_adapter cities hit this).
    raise UnsupportedPlatformError(f"Unsupported platform: {platform!r}")
