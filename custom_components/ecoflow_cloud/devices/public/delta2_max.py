from typing import Any

from homeassistant.components.sensor import SensorEntity

from custom_components.ecoflow_cloud.api import EcoflowApiClient
from custom_components.ecoflow_cloud.devices.internal.delta2_max import Delta2Max as InternalDelta2Max
from custom_components.ecoflow_cloud.devices.public.data_bridge import to_plain
from custom_components.ecoflow_cloud.sensor import (
    LongRemainSensorEntity,
    MiscSensorEntity,
    PlainPercentSensorEntity,
    StatusSensorEntity,
    TempSensorEntity,
    VoltSensorEntity,
    WattsSensorEntity,
)

# The public API reports the generator auto start/stop thresholds under shorter keys than the
# internal (app) API. The number entities keep their internal keys (and unique ids), so the
# public values are copied onto those keys.
_GEN_LEVEL_ALIASES = {
    "bms_emsStatus.minOpenOilEb": "bms_emsStatus.minOpenOilEbSoc",
    "bms_emsStatus.maxCloseOilEb": "bms_emsStatus.maxCloseOilEbSoc",
}

# Smart Generator attached to the DELTA 2 Max. The public quota carries it as oil_oilStatus_1
# and oil_oilStatus_2 (seen with identical values for one generator); status pushes may carry
# it with typeCode "oilStatus", which to_plain turns into "unknown_oilStatus".
_GEN_PUSH_PREFIX = "unknown_oilStatus."
_GEN_PREFIX_1 = "oil_oilStatus_1."


def _generator_sensors(client: EcoflowApiClient, device: Any, index: int, primary: bool) -> list[SensorEntity]:
    # Primary slot: enabled as soon as the quota carries the key (auto_enable); second slot: off.
    e, a = False, primary
    p = f"oil_oilStatus_{index}."
    n = "Generator" if index == 1 else f"Generator {index}"
    return [
        PlainPercentSensorEntity(client, device, p + "oilVal", f"{n} Fuel Level", e, a),
        MiscSensorEntity(client, device, p + "motorState", f"{n} Motor State", e, a),
        WattsSensorEntity(client, device, p + "totalPower", f"{n} Total Power", e, a),
        WattsSensorEntity(client, device, p + "acPower", f"{n} AC Power", e, a),
        WattsSensorEntity(client, device, p + "dcPower", f"{n} DC Power", e, a),
        VoltSensorEntity(client, device, p + "acVol", f"{n} AC Volts", False, False),
        WattsSensorEntity(client, device, p + "oilMaxOutPower", f"{n} Max Output Power", False, False),
        MiscSensorEntity(client, device, p + "motorUseTime", f"{n} Motor Use Time", e, a),
        LongRemainSensorEntity(client, device, p + "remainTime", f"{n} Remaining Time", e, a),
        TempSensorEntity(client, device, p + "temp", f"{n} Temperature", e, a),
        MiscSensorEntity(client, device, p + "errCode", f"{n} Error Code", False, False),
        MiscSensorEntity(client, device, p + "sysMode", f"{n} System Mode", False, False),
        MiscSensorEntity(client, device, p + "type", f"{n} Type", False, False),
    ]


class Delta2Max(InternalDelta2Max):
    def sensors(self, client: EcoflowApiClient) -> list[SensorEntity]:
        res = list(super().sensors(client))
        # Generator 1 is the one the app shows; the second slot is kept but disabled by default.
        res.extend(_generator_sensors(client, self, 1, True))
        res.extend(_generator_sensors(client, self, 2, False))
        return res

    def normalize_params(self, params: dict[str, Any]) -> dict[str, Any]:
        for public_key, internal_key in _GEN_LEVEL_ALIASES.items():
            if public_key in params:
                params[internal_key] = params[public_key]
        for key in [k for k in params if k.startswith(_GEN_PUSH_PREFIX)]:
            params[_GEN_PREFIX_1 + key[len(_GEN_PUSH_PREFIX) :]] = params[key]
        return params

    def _prepare_data(self, raw_data) -> dict[str, Any]:
        res = super()._prepare_data(raw_data)
        res = to_plain(res)
        res["params"] = self.normalize_params(res.get("params", {}))
        return res

    def _status_sensor(self, client: EcoflowApiClient) -> StatusSensorEntity:
        return StatusSensorEntity(client, self)
