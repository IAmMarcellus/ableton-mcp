"""Address, inspect and clear individual pads on a Live Drum Rack."""

from typing import List, Optional, Tuple, Union

from ..host import LIVE_API_ERRORS, DeviceClient, LiveObject, Payload


class DrumPadsMixin(DeviceClient):
    """Pad operations used by Drum Rack edits and track inspection."""

    def _get_drum_pad_by_note(self, rack: LiveObject, note: int) -> Tuple[int, LiveObject]:
        for pad_index, pad in enumerate(list(rack.drum_pads)):
            if self._pad_note(pad, pad_index) == note:
                return pad_index, pad
        raise ValueError("No Drum Rack pad found for MIDI note {0}".format(note))

    def _pad_note(self, pad: LiveObject, pad_index: int) -> int:
        if hasattr(pad, "note"):
            return int(pad.note)
        return pad_index

    def _normalize_midi_note(self, value: Optional[Union[str, float]], field_name: str) -> int:
        if value is None:
            raise ValueError("{0} is required".format(field_name))
        if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
            raise ValueError("{0} must be an integer".format(field_name))
        note = int(value)
        if note < 0 or note > 127:
            raise ValueError("{0} must be between 0 and 127".format(field_name))
        return note

    def _delete_all_pad_chains(self, pad: LiveObject) -> None:
        if not hasattr(pad, "delete_all_chains"):
            raise RuntimeError(
                "This Ableton Live version does not expose DrumPad.delete_all_chains"
            )
        pad.delete_all_chains()

    def _pad_has_any_devices(self, pad: LiveObject) -> bool:
        return self._count_pad_devices(pad) > 0

    def _count_pad_devices(self, pad: LiveObject) -> int:
        count = 0
        if not hasattr(pad, "chains"):
            return count
        for chain in list(pad.chains):
            if hasattr(chain, "devices"):
                count += len(list(chain.devices))
        return count

    def _pad_device_count_from_info(self, pad_info: Payload) -> int:
        count = 0
        for chain in pad_info.get("chains", []):
            count += len(chain.get("devices", []))
        return count

    def _serialize_drum_pad(self, pad: LiveObject, pad_index: int) -> Payload:
        return {
            "pad_index": pad_index,
            "note": self._pad_note(pad, pad_index),
            "name": pad.name if hasattr(pad, "name") else "",
            "mute": bool(pad.mute) if hasattr(pad, "mute") else False,
            "solo": bool(pad.solo) if hasattr(pad, "solo") else False,
            "chains": self._serialize_pad_chains(pad),
        }

    def _serialize_pad_chains(self, pad: LiveObject) -> List[Payload]:
        chains = []
        if not hasattr(pad, "chains"):
            return chains
        for chain_index, chain in enumerate(list(pad.chains)):
            chains.append(self._serialize_chain(chain, chain_index))
        return chains

    def _serialize_chain(self, chain: LiveObject, chain_index: int) -> Payload:
        devices = []
        if hasattr(chain, "devices"):
            for device_index, device in enumerate(list(chain.devices)):
                devices.append(
                    {
                        "index": device_index,
                        "name": device.name,
                        "class_name": device.class_name,
                        "type": self._get_device_type(device),
                    }
                )

        result = {
            "index": chain_index,
            "name": chain.name if hasattr(chain, "name") else "",
            "devices": devices,
        }
        for attr in ["in_note", "out_note", "choke_group"]:
            if hasattr(chain, attr):
                try:
                    result[attr] = getattr(chain, attr)
                except LIVE_API_ERRORS:
                    pass
        return result
