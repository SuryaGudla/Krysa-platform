"""
Transcript buffering system for Meeting AI.
Aggregates partial utterances and detects sentence boundaries
before triggering question detection.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Callable, Optional, List


@dataclass
class BufferedUtterance:
    text: str
    speaker: str
    timestamp_ms: int
    received_at: float = field(default_factory=time.time)


class TranscriptBuffer:
    """
    Buffers transcript segments and combines related utterances.
    
    - Waits for silence (configurable gap) before emitting.
    - Combines utterances from same speaker within aggregation window.
    - Prevents premature answer generation from partial sentences.
    """
    
    def __init__(
        self,
        silence_threshold_ms: int = 1500,
        aggregation_window_ms: int = 3000,
        max_buffer_size: int = 10,
    ):
        self.silence_threshold_ms = silence_threshold_ms
        self.aggregation_window_ms = aggregation_window_ms
        self.max_buffer_size = max_buffer_size
        self._buffer: List[BufferedUtterance] = []
        self._flush_task: Optional[asyncio.Task] = None
        self._on_flush: Optional[Callable] = None
        self._last_speaker: str = ""
    
    def set_flush_callback(self, callback: Callable):
        """Set the callback for when buffer is flushed."""
        self._on_flush = callback
    
    async def add(self, text: str, speaker: str, timestamp_ms: int):
        """Add a new utterance to the buffer."""
        utterance = BufferedUtterance(
            text=text.strip(),
            speaker=speaker,
            timestamp_ms=timestamp_ms,
        )
        self._buffer.append(utterance)
        
        # Cancel existing flush timer
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
        
        # Check if speaker changed — flush previous speaker's buffer
        if self._last_speaker and speaker != self._last_speaker:
            await self._flush_speaker(self._last_speaker)
        
        self._last_speaker = speaker
        
        # Force flush if buffer too large
        if len(self._buffer) >= self.max_buffer_size:
            await self._flush_all()
            return
        
        # Start new flush timer (silence detection)
        self._flush_task = asyncio.create_task(self._delayed_flush())
    
    async def _delayed_flush(self):
        """Wait for silence threshold then flush."""
        await asyncio.sleep(self.silence_threshold_ms / 1000.0)
        await self._flush_all()
    
    async def _flush_speaker(self, speaker: str):
        """Flush all buffered utterances for a specific speaker."""
        speaker_utterances = [u for u in self._buffer if u.speaker == speaker]
        remaining = [u for u in self._buffer if u.speaker != speaker]
        
        if speaker_utterances:
            combined = self._combine_utterances(speaker_utterances)
            self._buffer = remaining
            if self._on_flush and combined.strip():
                await self._on_flush(combined, speaker, speaker_utterances[0].timestamp_ms)
    
    async def _flush_all(self):
        """Flush entire buffer, grouping by speaker."""
        if not self._buffer:
            return
        
        # Group by speaker (maintaining order)
        groups: List[tuple] = []  # (speaker, [utterances])
        current_speaker = None
        current_group: List[BufferedUtterance] = []
        
        for u in self._buffer:
            if u.speaker != current_speaker:
                if current_group:
                    groups.append((current_speaker, current_group))
                current_speaker = u.speaker
                current_group = [u]
            else:
                current_group.append(u)
        
        if current_group:
            groups.append((current_speaker, current_group))
        
        self._buffer = []
        
        # Emit each group
        for speaker, utterances in groups:
            combined = self._combine_utterances(utterances)
            if self._on_flush and combined.strip():
                await self._on_flush(combined, speaker, utterances[0].timestamp_ms)
    
    def _combine_utterances(self, utterances: List[BufferedUtterance]) -> str:
        """Combine multiple utterances into a single coherent text."""
        if not utterances:
            return ""
        
        texts = [u.text for u in utterances if u.text]
        if not texts:
            return ""
        
        # Simple join with space, avoiding double periods
        combined = ""
        for t in texts:
            if combined:
                # Don't add space if previous ends with punctuation and next starts with capital
                if combined[-1] in '.!?':
                    combined += " " + t
                else:
                    combined += " " + t
            else:
                combined = t
        
        return combined.strip()
    
    async def force_flush(self):
        """Force flush all pending utterances (e.g., on session end)."""
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
        await self._flush_all()
    
    @property
    def pending_count(self) -> int:
        return len(self._buffer)
