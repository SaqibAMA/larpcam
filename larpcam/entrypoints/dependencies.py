from typing import Annotated

from fastapi import Depends

from larpcam import config
from larpcam.adapters import postgres
from larpcam.adapters.images import PROVIDERS, PaperImages
from larpcam.service_layer import ports


def get_storage() -> ports.Storage:
    return postgres.storage


def get_live_images() -> ports.Images:
    return PROVIDERS[config.IMAGE_PROVIDER]()


def get_paper_images() -> ports.Images:
    return PaperImages()


Storage = Annotated[ports.Storage, Depends(get_storage)]
LiveImages = Annotated[ports.Images, Depends(get_live_images)]
Paper = Annotated[ports.Images, Depends(get_paper_images)]
