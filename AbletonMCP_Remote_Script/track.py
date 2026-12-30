"""Compatibility surface for existing TrackMixin hosts."""

from .commands.arrangement import ArrangementMixin
from .commands.clip_program_change import ClipProgramChangeMixin
from .commands.groups import GroupsMixin
from .commands.notes import NotesMixin
from .commands.recording import RecordingMixin
from .commands.routing import RoutingMixin
from .commands.samples import SamplesMixin
from .commands.session_clips import SessionClipsMixin
from .commands.tracks import TracksMixin


class TrackMixin(
    TracksMixin,
    SessionClipsMixin,
    NotesMixin,
    ClipProgramChangeMixin,
    SamplesMixin,
    RecordingMixin,
    RoutingMixin,
    GroupsMixin,
    ArrangementMixin,
):
    """Collect the command groups used by the Live control surface."""
