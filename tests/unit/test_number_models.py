import uuid
from decimal import Decimal

import pytest

from app.models.numbers import Numbers, Provider, Service


class TestServiceValidation:
    def test_accepts_canonical_name(self) -> None:
        service = Service(name="google")
        assert service.name == "google"

    def test_normalizes_whitespace_and_case(self) -> None:
        service = Service(name="  YouTube \t")
        assert service.name == "youtube"

    @pytest.mark.parametrize("raw_name", ["", "   ", "\t\n"])
    def test_rejects_blank_name(self, raw_name: str) -> None:
        with pytest.raises(ValueError):
            Service(name=raw_name)


class TestProviderValidation:
    def test_accepts_canonical_name_and_alias(self) -> None:
        provider = Provider(name="grizzly_sms", alias="Grizzly SMS")
        assert provider.name == "grizzly_sms"
        assert provider.alias == "Grizzly SMS"

    def test_normalizes_name_and_trims_alias_preserving_case(self) -> None:
        provider = Provider(name="  Grizzly_SMS ", alias="  Grizzly Primary  ")
        assert provider.name == "grizzly_sms"
        assert provider.alias == "Grizzly Primary"

    @pytest.mark.parametrize("raw_name", ["", "   ", "\t"])
    def test_rejects_blank_name(self, raw_name: str) -> None:
        with pytest.raises(ValueError):
            Provider(name=raw_name, alias="Valid Alias")

    @pytest.mark.parametrize("raw_alias", ["", "   ", "\n\t"])
    def test_rejects_blank_alias(self, raw_alias: str) -> None:
        with pytest.raises(ValueError):
            Provider(name="grizzly_sms", alias=raw_alias)


class TestNumbersValidation:
    def _valid_kwargs(self) -> dict:
        return {
            "identity_id": uuid.uuid4(),
            "service_id": uuid.uuid4(),
            "provider_id": uuid.uuid4(),
            "phone_number": "525512345678",
            "price": Decimal("12.3456"),
            "currency": "MXN",
            "provider_activation_id": "act-987654",
        }

    def test_accepts_valid_attributes_including_zero_price(self) -> None:
        zero_row = Numbers(**(self._valid_kwargs() | {"price": Decimal("0")}))
        assert zero_row.price == Decimal("0")
        assert zero_row.currency == "MXN"
        assert zero_row.phone_number == "525512345678"

        decimal_row = Numbers(**(self._valid_kwargs() | {"price": Decimal("0.0850"), "currency": "USD"}))
        assert decimal_row.price == Decimal("0.0850")
        assert decimal_row.currency == "USD"

    @pytest.mark.parametrize(
        "raw_phone",
        ["525512345678", "+52 55-1234-5678", "  00525512345678  "],
    )
    def test_preserves_raw_phone_number_verbatim(self, raw_phone: str) -> None:
        row = Numbers(**(self._valid_kwargs() | {"phone_number": raw_phone}))
        assert row.phone_number == raw_phone

    @pytest.mark.parametrize("raw_phone", ["", "   ", "\t"])
    def test_rejects_blank_phone_number(self, raw_phone: str) -> None:
        with pytest.raises(ValueError):
            Numbers(**(self._valid_kwargs() | {"phone_number": raw_phone}))

    @pytest.mark.parametrize("raw_activation_id", ["", "   ", "\n"])
    def test_rejects_blank_provider_activation_id(self, raw_activation_id: str) -> None:
        with pytest.raises(ValueError):
            Numbers(**(self._valid_kwargs() | {"provider_activation_id": raw_activation_id}))

    @pytest.mark.parametrize(
        "bad_price",
        [Decimal("-0.01"), Decimal("-1"), -5, True, False, Decimal("NaN"), Decimal("Infinity")],
    )
    def test_rejects_invalid_price(self, bad_price) -> None:
        with pytest.raises(ValueError):
            Numbers(**(self._valid_kwargs() | {"price": bad_price}))

    @pytest.mark.parametrize("bad_currency", ["", "mx", "mxn", "US", "USDD", "123", "MX1", "MEXICO"])
    def test_rejects_invalid_currency(self, bad_currency: str) -> None:
        with pytest.raises(ValueError):
            Numbers(**(self._valid_kwargs() | {"currency": bad_currency}))
