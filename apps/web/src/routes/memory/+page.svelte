<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import type { Memory, Preference, MemoryType } from '$lib/types/memory';
  import {
    listMemories, createMemory, deleteMemory, searchMemories,
    listPreferences, setPreference, deletePreference, cleanupExpired,
  } from '$lib/services/memory';

  let memories = $state<Memory[]>([]);
  let preferences = $state<Preference[]>([]);
  let isLoading = $state(true);
  let error = $state('');
  let success = $state('');

  let activeTab = $state<'memories' | 'preferences' | 'search'>('memories');
  let filterType = $state<string>('');

  // Create memory form
  let showCreateForm = $state(false);
  let newContent = $state('');
  let newType = $state<string>('long_term');
  let newCategory = $state('general');
  let newImportance = $state(0.5);

  // Preference form
  let showPrefForm = $state(false);
  let prefKey = $state('');
  let prefValue = $state('');
  let prefCategory = $state('general');

  // Search
  let searchQuery = $state('');
  let searchResults = $state<Memory[]>([]);
  let isSearching = $state(false);

  const typeLabels: Record<string, string> = {
    long_term: '🧠 Long-Term',
    short_term: '⏱️ Short-Term',
    preference: '⚙️ Preference',
    semantic: '🔗 Semantic',
    conversation: '💬 Conversation',
    summary: '📝 Summary',
  };

  const typeColors: Record<string, string> = {
    long_term: 'bg-purple-100 text-purple-700',
    short_term: 'bg-yellow-100 text-yellow-700',
    preference: 'bg-blue-100 text-blue-700',
    semantic: 'bg-green-100 text-green-700',
    conversation: 'bg-gray-100 text-gray-700',
    summary: 'bg-indigo-100 text-indigo-700',
  };

  const filteredMemories = $derived(() => {
    if (!filterType) return memories;
    return memories.filter((m) => m.memory_type === filterType);
  });

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }
    await loadData();
  });

  async function loadData() {
    isLoading = true;
    error = '';
    try {
      [memories, preferences] = await Promise.all([listMemories({ limit: 100 }), listPreferences()]);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load data';
    } finally {
      isLoading = false;
    }
  }

  async function handleCreateMemory() {
    if (!newContent.trim()) return;
    error = '';
    try {
      const memory = await createMemory({
        content: newContent.trim(),
        memory_type: newType,
        category: newCategory,
        importance: newImportance,
      });
      memories = [memory, ...memories];
      newContent = '';
      showCreateForm = false;
      success = 'Memory created';
      setTimeout(() => (success = ''), 3000);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to create';
    }
  }

  async function handleDeleteMemory(id: string) {
    try {
      await deleteMemory(id);
      memories = memories.filter((m) => m.id !== id);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }

  async function handleSetPreference() {
    if (!prefKey.trim() || !prefValue.trim()) return;
    error = '';
    try {
      const pref = await setPreference({
        key: prefKey.trim(),
        value: prefValue.trim(),
        category: prefCategory,
        source: 'explicit',
      });
      // Update or add
      const idx = preferences.findIndex((p) => p.key === pref.key);
      if (idx >= 0) {
        preferences = [...preferences.slice(0, idx), pref, ...preferences.slice(idx + 1)];
      } else {
        preferences = [pref, ...preferences];
      }
      prefKey = '';
      prefValue = '';
      showPrefForm = false;
      success = 'Preference saved';
      setTimeout(() => (success = ''), 3000);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to save preference';
    }
  }

  async function handleDeletePreference(key: string) {
    try {
      await deletePreference(key);
      preferences = preferences.filter((p) => p.key !== key);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }

  async function handleSearch() {
    if (!searchQuery.trim()) return;
    isSearching = true;
    error = '';
    try {
      searchResults = await searchMemories(searchQuery.trim(), 10);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Search failed';
    } finally {
      isSearching = false;
    }
  }

  async function handleCleanup() {
    try {
      const result = await cleanupExpired();
      success = `Cleaned ${result.cleaned} expired memories`;
      setTimeout(() => (success = ''), 3000);
      await loadData();
    } catch (e) {
      error = e instanceof Error ? e.message : 'Cleanup failed';
    }
  }
</script>

<svelte:head>
  <title>Memory - Krysa AI</title>
</svelte:head>

<div class="min-h-screen bg-gray-50">
  <header class="bg-white border-b px-6 py-4 flex items-center justify-between sticky top-0 z-10">
    <div class="flex items-center gap-4">
      <a href="/dashboard" class="text-gray-500 hover:text-gray-700" aria-label="Back to dashboard">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
        </svg>
      </a>
      <h1 class="text-xl font-bold text-gray-900">Memory Management</h1>
    </div>
    <div class="flex items-center gap-2">
      <button onclick={handleCleanup} class="px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">
        🧹 Cleanup Expired
      </button>
      <button
        onclick={() => (showCreateForm = !showCreateForm)}
        class="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm font-medium"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
        </svg>
        Add Memory
      </button>
    </div>
  </header>

  <main class="max-w-6xl mx-auto px-6 py-8">
    {#if error}
      <div class="mb-4 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">{error}</div>
    {/if}
    {#if success}
      <div class="mb-4 p-4 bg-green-50 border border-green-200 text-green-700 rounded-lg text-sm">{success}</div>
    {/if}

    <!-- Stats overview -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
      <div class="bg-white rounded-xl border p-4">
        <p class="text-2xl font-bold text-gray-900">{memories.length}</p>
        <p class="text-xs text-gray-500">Total Memories</p>
      </div>
      <div class="bg-white rounded-xl border p-4">
        <p class="text-2xl font-bold text-purple-600">{memories.filter((m) => m.memory_type === 'long_term').length}</p>
        <p class="text-xs text-gray-500">Long-Term</p>
      </div>
      <div class="bg-white rounded-xl border p-4">
        <p class="text-2xl font-bold text-blue-600">{preferences.length}</p>
        <p class="text-xs text-gray-500">Preferences</p>
      </div>
      <div class="bg-white rounded-xl border p-4">
        <p class="text-2xl font-bold text-indigo-600">{memories.filter((m) => m.memory_type === 'summary').length}</p>
        <p class="text-xs text-gray-500">Summaries</p>
      </div>
    </div>

    <!-- Create Memory Form -->
    {#if showCreateForm}
      <div class="bg-white rounded-xl border p-6 mb-6">
        <h3 class="text-sm font-semibold text-gray-700 mb-4">Add New Memory</h3>
        <div class="space-y-4">
          <textarea
            bind:value={newContent}
            placeholder="What should I remember?"
            rows={3}
            class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
          ></textarea>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label for="mem-type" class="block text-xs font-medium text-gray-500 mb-1">Type</label>
              <select id="mem-type" bind:value={newType} class="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm">
                <option value="long_term">Long-Term</option>
                <option value="short_term">Short-Term</option>
                <option value="semantic">Semantic</option>
              </select>
            </div>
            <div>
              <label for="mem-cat" class="block text-xs font-medium text-gray-500 mb-1">Category</label>
              <input id="mem-cat" type="text" bind:value={newCategory} placeholder="general" class="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm" />
            </div>
            <div>
              <label for="mem-imp" class="block text-xs font-medium text-gray-500 mb-1">Importance: {newImportance.toFixed(1)}</label>
              <input id="mem-imp" type="range" min="0" max="1" step="0.1" bind:value={newImportance} class="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600" />
            </div>
          </div>
          <div class="flex gap-2">
            <button onclick={handleCreateMemory} disabled={!newContent.trim()} class="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors">
              Save Memory
            </button>
            <button onclick={() => (showCreateForm = false)} class="px-4 py-2 bg-gray-100 text-gray-700 text-sm rounded-lg hover:bg-gray-200 transition-colors">
              Cancel
            </button>
          </div>
        </div>
      </div>
    {/if}

    <!-- Tabs -->
    <div class="flex gap-1 bg-gray-100 rounded-lg p-1 mb-6">
      <button onclick={() => (activeTab = 'memories')} class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors {activeTab === 'memories' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}">
        Memories
      </button>
      <button onclick={() => (activeTab = 'preferences')} class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors {activeTab === 'preferences' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}">
        Preferences
      </button>
      <button onclick={() => (activeTab = 'search')} class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors {activeTab === 'search' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}">
        Semantic Search
      </button>
    </div>

    {#if isLoading}
      <div class="flex items-center justify-center py-20">
        <div class="w-8 h-8 border-4 border-gray-200 border-t-blue-500 rounded-full animate-spin"></div>
      </div>
    {:else if activeTab === 'memories'}
      <!-- Type filter -->
      <div class="flex flex-wrap gap-2 mb-4">
        <button onclick={() => (filterType = '')} class="px-3 py-1 text-xs rounded-full transition-colors {!filterType ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}">All</button>
        {#each Object.entries(typeLabels) as [key, label]}
          <button onclick={() => (filterType = key)} class="px-3 py-1 text-xs rounded-full transition-colors {filterType === key ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}">{label}</button>
        {/each}
      </div>

      {#if filteredMemories().length === 0}
        <div class="text-center py-16 text-gray-500">
          <p class="text-lg mb-2">No memories yet</p>
          <p class="text-sm">Memories are created automatically during conversations or manually above.</p>
        </div>
      {:else}
        <div class="space-y-3">
          {#each filteredMemories() as memory (memory.id)}
            <div class="bg-white rounded-xl border p-4 hover:shadow-sm transition-shadow group">
              <div class="flex items-start justify-between gap-4">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-1.5">
                    <span class="px-2 py-0.5 text-xs rounded-full {typeColors[memory.memory_type] || 'bg-gray-100 text-gray-600'}">
                      {typeLabels[memory.memory_type] || memory.memory_type}
                    </span>
                    <span class="text-xs text-gray-400">{memory.category}</span>
                    <span class="text-xs text-gray-300">·</span>
                    <span class="text-xs text-gray-400">importance: {memory.importance.toFixed(1)}</span>
                    {#if memory.access_count > 0}
                      <span class="text-xs text-gray-300">·</span>
                      <span class="text-xs text-gray-400">accessed {memory.access_count}×</span>
                    {/if}
                  </div>
                  <p class="text-sm text-gray-800 whitespace-pre-wrap">{memory.content}</p>
                  {#if memory.summary}
                    <p class="text-xs text-gray-500 mt-1 italic">Summary: {memory.summary}</p>
                  {/if}
                </div>
                <button
                  onclick={() => handleDeleteMemory(memory.id)}
                  class="p-1.5 text-gray-300 hover:text-red-500 rounded opacity-0 group-hover:opacity-100 transition-all"
                  title="Delete memory"
                >
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              </div>
            </div>
          {/each}
        </div>
      {/if}

    {:else if activeTab === 'preferences'}
      <!-- Add preference button -->
      {#if !showPrefForm}
        <button onclick={() => (showPrefForm = true)} class="mb-4 text-sm text-blue-600 hover:text-blue-700 font-medium">+ Add Preference</button>
      {:else}
        <div class="bg-white rounded-xl border p-4 mb-4">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input type="text" bind:value={prefKey} placeholder="Key (e.g. tone)" class="px-3 py-2 border border-gray-200 rounded-lg text-sm" />
            <input type="text" bind:value={prefValue} placeholder="Value (e.g. casual)" class="px-3 py-2 border border-gray-200 rounded-lg text-sm" />
            <input type="text" bind:value={prefCategory} placeholder="Category" class="px-3 py-2 border border-gray-200 rounded-lg text-sm" />
          </div>
          <div class="flex gap-2 mt-3">
            <button onclick={handleSetPreference} disabled={!prefKey.trim() || !prefValue.trim()} class="px-4 py-1.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors">Save</button>
            <button onclick={() => (showPrefForm = false)} class="px-4 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">Cancel</button>
          </div>
        </div>
      {/if}

      {#if preferences.length === 0}
        <div class="text-center py-16 text-gray-500">
          <p class="text-lg mb-2">No preferences set</p>
          <p class="text-sm">Add preferences so Krysa AI can personalize responses.</p>
        </div>
      {:else}
        <div class="bg-white rounded-xl border divide-y">
          {#each preferences as pref (pref.id)}
            <div class="px-5 py-3 flex items-center justify-between hover:bg-gray-50 group">
              <div class="flex items-center gap-4">
                <div>
                  <span class="text-sm font-mono font-medium text-gray-900">{pref.key}</span>
                  <span class="text-xs text-gray-400 ml-2">[{pref.category}]</span>
                </div>
                <span class="text-sm text-gray-600">{pref.value}</span>
              </div>
              <div class="flex items-center gap-3">
                <span class="text-xs text-gray-400">confidence: {(pref.confidence * 100).toFixed(0)}%</span>
                <span class="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-500">{pref.source}</span>
                <button
                  onclick={() => handleDeletePreference(pref.key)}
                  class="p-1 text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-all"
                  title="Delete"
                >
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            </div>
          {/each}
        </div>
      {/if}

    {:else if activeTab === 'search'}
      <div class="bg-white rounded-xl border p-6 mb-6">
        <h3 class="text-sm font-semibold text-gray-700 mb-3">Semantic Memory Search</h3>
        <p class="text-xs text-gray-400 mb-4">Search your memories using natural language. Results are ranked by semantic similarity.</p>
        <div class="flex gap-2">
          <input
            type="text"
            bind:value={searchQuery}
            placeholder="What are you looking for?"
            onkeydown={(e) => { if (e.key === 'Enter') handleSearch(); }}
            class="flex-1 px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onclick={handleSearch}
            disabled={!searchQuery.trim() || isSearching}
            class="px-5 py-2.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {#if isSearching}
              <span class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin inline-block"></span>
            {:else}
              Search
            {/if}
          </button>
        </div>
      </div>

      {#if searchResults.length > 0}
        <h4 class="text-sm font-medium text-gray-600 mb-3">Results ({searchResults.length})</h4>
        <div class="space-y-3">
          {#each searchResults as memory (memory.id)}
            <div class="bg-white rounded-xl border p-4">
              <div class="flex items-center gap-2 mb-1.5">
                <span class="px-2 py-0.5 text-xs rounded-full {typeColors[memory.memory_type] || 'bg-gray-100 text-gray-600'}">
                  {typeLabels[memory.memory_type] || memory.memory_type}
                </span>
                <span class="text-xs text-gray-400">{memory.category}</span>
              </div>
              <p class="text-sm text-gray-800">{memory.content}</p>
            </div>
          {/each}
        </div>
      {:else if searchQuery && !isSearching}
        <p class="text-center text-gray-500 text-sm py-8">No results found. Try a different query.</p>
      {/if}
    {/if}
  </main>
</div>
