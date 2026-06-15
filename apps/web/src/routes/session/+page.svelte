<script lang="ts">
  // Live session page
  let isListening = $state(false);
  let entries: Array<{speaker: string, text: string, time: string}> = $state([]);
</script>

<div class="min-h-screen bg-gray-100">
  <!-- Top bar -->
  <div class="bg-white px-6 py-3 flex items-center justify-between shadow-sm">
    <div class="flex items-center gap-4">
      <span class="px-3 py-1 rounded-full text-xs font-bold {isListening ? 'bg-red-100 text-red-600' : 'bg-gray-100 text-gray-600'}">
        {isListening ? '● LIVE' : '⏸ PAUSED'}
      </span>
    </div>
    <span class="font-bold">Krysa AI Live Session</span>
    <button class="bg-red-500 text-white px-4 py-2 rounded-lg text-sm">End Session</button>
  </div>

  <div class="flex h-[calc(100vh-60px)]">
    <!-- Conversation -->
    <div class="flex-1 p-4">
      <div class="bg-white rounded-2xl h-full p-6 shadow-sm flex flex-col">
        <h3 class="font-bold mb-4">Live Conversation</h3>
        <div class="flex-1 overflow-y-auto space-y-3">
          {#each entries as entry}
            <div class="p-3 rounded-xl {entry.speaker === 'AI' ? 'bg-blue-50' : 'bg-gray-50'}">
              <p class="text-xs font-semibold text-gray-500">{entry.speaker} · {entry.time}</p>
              <p class="mt-1 text-sm">{entry.text}</p>
            </div>
          {/each}
        </div>
        <div class="mt-4 flex gap-2">
          <input type="text" placeholder="Type what the other person said..." class="flex-1 border rounded-xl px-4 py-2 text-sm" />
          <button class="bg-blue-600 text-white px-4 py-2 rounded-xl">Send</button>
        </div>
      </div>
    </div>
    <!-- Controls -->
    <div class="w-80 p-4">
      <div class="bg-white rounded-2xl p-6 shadow-sm space-y-4">
        <h3 class="font-bold">Controls</h3>
        <button onclick={() => isListening = !isListening}
          class="w-full py-3 rounded-xl font-medium {isListening ? 'bg-orange-500 text-white' : 'bg-green-500 text-white'}">
          {isListening ? 'Pause' : 'Start Listening'}
        </button>
        <div>
          <label class="text-xs text-gray-500">AI Model</label>
          <select class="w-full border rounded-xl px-3 py-2 mt-1">
            <option>Gemini 2.5 Flash</option>
            <option>Local (Ollama)</option>
          </select>
        </div>
      </div>
    </div>
  </div>
</div>
