import asyncio
import io

import pytest
from PIL import Image

from larpcam.domain.exceptions import BadPhoto, EveryoneOutOfLarps, OutOfLarps, UnknownLarp
from larpcam.service_layer import services
from larpcam.service_layer.ports import ImageRefused, StorageDown, UnknownUser
from tests.fakes import FakeImages, photo


def sign_in(storage, who="ann"):
    return asyncio.run(services.sign_in("google", who, f"{who}@example.com", who, storage))


def larp(storage, images, user_id, raw=None, larp_id="speaker", twist="", consent=True, total=200):
    return asyncio.run(services.make_larp(user_id, raw or photo(), larp_id, twist, consent, total, storage, images))


def larps_until_blocked(storage, images, user_id, error=OutOfLarps, **options):
    for made in range(100):
        try:
            larp(storage, images, user_id, **options)
        except error:
            return made


def test_signing_in_again_keeps_the_same_id_and_updates_the_profile(storage):
    first = sign_in(storage)
    assert sign_in(storage, "bo") != first
    assert asyncio.run(services.sign_in("google", "ann", "new@example.com", "Ann", storage)) == first
    assert storage.users["google", "ann"].email == "new@example.com"


def test_ten_on_the_first_day_then_three_per_day_they_show_up(storage, images):
    ann = sign_in(storage)
    assert larps_until_blocked(storage, images, ann) == 10
    storage.next_day()
    assert larps_until_blocked(storage, images, ann) == 3
    for _ in range(4):
        storage.next_day()
    assert larps_until_blocked(storage, images, ann) == 3
    assert larps_until_blocked(storage, images, sign_in(storage, "bo")) == 10


def test_unused_larps_carry_over(storage, images):
    ann = sign_in(storage)
    for _ in range(4):
        larp(storage, images, ann)
    storage.next_day()
    asyncio.run(services.visit(ann, storage))
    storage.next_day()
    assert larps_until_blocked(storage, images, ann) == 12


def test_larps_left_matches_what_they_can_make(storage, images):
    ann = sign_in(storage)

    def left():
        return asyncio.run(services.larps_left(ann, storage))

    assert left() == 10
    larp(storage, images, ann)
    assert left() == 9
    storage.next_day()
    assert left() == 12 == larps_until_blocked(storage, images, ann)
    assert left() == 0


def test_opening_the_app_many_times_in_a_day_earns_nothing_extra(storage, images):
    ann = sign_in(storage)
    for _ in range(20):
        asyncio.run(services.visit(ann, storage))
        sign_in(storage)
    assert larps_until_blocked(storage, images, ann) == 10


def test_our_failures_are_free_but_refusals_are_not(storage, images):
    ann = sign_in(storage)
    images.error = RuntimeError("provider down")
    with pytest.raises(services.ImageFailed):
        larp(storage, images, ann)
    images.error = ImageRefused()
    with pytest.raises(ImageRefused):
        larp(storage, images, ann)
    images.error = None
    assert larps_until_blocked(storage, images, ann) == 9


def test_everyone_shares_the_daily_cap(storage, images):
    ann, bo = sign_in(storage), sign_in(storage, "bo")
    assert larps_until_blocked(storage, images, ann, total=12) == 10
    assert larps_until_blocked(storage, images, bo, EveryoneOutOfLarps, total=12) == 2


def test_larp_is_taken_under_the_lock_before_the_provider_is_called(storage, images):
    ann = sign_in(storage)
    images.error = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        larp(storage, images, ann)
    assert storage.kinds == ["sign_in", "larp_started"] and storage.locks == 1


def test_finished_larp_is_recorded(storage, images):
    ann = sign_in(storage)
    assert larp(storage, images, ann, twist=" everyone in hats ") == photo()
    assert "small local tech meetup" in images.sent[0][1] and "'everyone in hats'" in images.sent[0][1]
    done = storage.events[-1]
    assert (done.kind, done.larp, done.live, done.model) == ("larp_made", "speaker", True, "fake-model")
    assert done.seconds is not None


def test_paper_is_free(storage):
    ann = sign_in(storage)
    paper = FakeImages(live=False)
    for _ in range(12):
        larp(storage, paper, ann)
    assert "larp_started" not in storage.kinds
    assert larps_until_blocked(storage, FakeImages(), ann) == 10


@pytest.mark.parametrize(
    "options, error",
    [
        ({"raw": b"not a photo"}, BadPhoto), ({"raw": photo()[:900]}, BadPhoto), ({"raw": photo((100, 100))}, BadPhoto),
        ({"raw": photo((2000, 300))}, BadPhoto), ({"raw": photo((9000, 6000))}, BadPhoto),
        ({"consent": False}, services.NoConsent), ({"larp_id": "nope"}, UnknownLarp),
    ],
)
def test_bad_requests_cost_nothing(storage, images, options, error):
    ann = sign_in(storage)
    with pytest.raises(error):
        larp(storage, images, ann, **options)
    assert not images.sent and storage.kinds == ["sign_in"]


def test_photo_is_upright_shrunk_and_stripped_before_it_is_sent(storage, images):
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x010F] = "SecretPhone"
    larp(storage, images, sign_in(storage), photo((4000, 3000), exif=exif))
    image = Image.open(io.BytesIO(images.sent[0][0]))
    assert image.size == (768, 1024)
    assert not image.getexif()


def test_database_outage_blocks_live_larps_but_not_visits_or_sign_out(storage, images):
    ann = sign_in(storage)
    storage.down = True
    asyncio.run(services.visit(ann, storage))
    asyncio.run(services.sign_out(ann, storage))
    with pytest.raises(StorageDown):
        larp(storage, images, ann)
    assert not images.sent


def test_deleted_user_cannot_larp(storage, images):
    with pytest.raises(UnknownUser):
        larp(storage, images, 99)
    with pytest.raises(UnknownUser):
        asyncio.run(services.visit(99, storage))
    assert not images.sent
