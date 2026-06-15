<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import type { Agent } from '$lib/types/agent';
  import { listAgents, listTemplates, deleteAgent, duplicateAgent } from '$lib/services/agents';

  let agents = $state<Agent[]>([]);
  let templates = $state<Agent[]>([]);
  let isLoading = $state(true);
  let error = $state('');
  let activeTab = $state<'agents' | 'templates'>('agents');
  let searchQuery = $state('');
  let deleteConfirm = $state<string | null>(null);

  const filteredAgents = $derived(() => {
    const list = activeTab === 'agents' ? agents : templates;
    if (!searchQuery.trim()) return list;
    const q = searchQuery.toLowerCase();
    return list.filter(
      (a) => a.name.toLowerCase().includes(q) || a.description.toLowerCase().includes(q)
    );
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
      [agents, templates] = await Promise.all([listAgents(), listTemplates()]);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load agents';
    } finally {
      isLoading = false;
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteAgent(id);
      agents = agents.filter((a) => a.id !== id);
      templates = templates.filter((a) => a.id !== id);
      deleteConfirm = null;
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }

  async function handleDuplicate(id: string) {
    try {
      const newAgent = await duplicateAgent(id);
      agents = [newAgent, ...agents];
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to duplicate';
    }
  }
</script>

<svelte:head>
  <title>Agents - Krysa AI</title>
</svelte:head>

<div class="min-h-screen bg-gray-50">
  <!-- Header -->
  <header class="bg-white border-b px-6 py-4 flex items-center justify-between sticky top-0 z-10">
    <div class="flex items-center gap-4">
      <a href="/dashboard" class="text-gray-500 hover:text-gray-700">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
        </svg>
      </a>
      <h1 class="text-xl font-bold text-gray-900">Agent Management</h1>
    </div>
    <a
      href="/agents/new"
      class="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm font-medium"
    >
      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
      </svg>
      Create Agent
    </a>
  </header>

  <main class="max-w-7xl mx-auto px-6 py-8">
    <!-- Tabs & Search -->
    <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6">
      <div class="flex gap-1 bg-gray-100 rounded-lg p-1">
        <button
          onclick={() => (activeTab = 'agents')}
          class="px-4 py-2 text-sm font-medium rounded-md transition-colors {activeTab === 'agents' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}"
        >
          My Agents ({agents.length})
        </button>
        <button
          onclick={() => (activeTab = 'templates')}
          class="px-4 py-2 text-sm font-medium rounded-md transition-colors {activeTab === 'templates' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}"
        >
          Templates ({templates.length})
        </button>
      </div>
      <input
        type="text"
        placeholder="Search agents..."
        bind:value={searchQuery}
        class="w-full sm:w-64 px-4 py-2 border border-gray-200 rounded-lg text-sm placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
      />
    </div>

    {#if error}
      <div class="mb-6 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">{error}</div>
    {/if}

    {#if isLoading}
      <div class="flex items-center justify-center py-20">
        <div class="w-8 h-8 border-4 border-gray-200 border-t-blue-500 rounded-full animate-spin"></div>
      </div>
    {:else if filteredAgents().length === 0}
      <div class="text-center py-20">
        <div class="w-16 h-16 mx-auto mb-4 bg-gray-100 rounded-2xl flex items-center justify-center">
          <svg class="w-8 h-8 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
          </svg>
        </div>
        <h3 class="text-lg font-semibold text-gray-900 mb-1">
          {activeTab === 'templates' ? 'No templates yet' : 'No agents yet'}
        </h3>
        <p class="text-sm text-gray-500 mb-4">
          {activeTab === 'templates' ? 'Create a template to reuse agent configurations' : 'Create your first AI agent to get started'}
        </p>
        <a href="/agents/new" class="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm font-medium">
          Create {activeTab === 'templates' ? 'Template' : 'Agent'}
        </a>
      </div>
    {:else}
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {#each filteredAgents() as agent (agent.id)}
          <div class="bg-white rounded-xl border border-gray-200 p-5 hover:shadow-md transition-shadow group relative">
            <!-- Status badge -->
            <div class="absolute top-4 right-4 flex items-center gap-2">
              {#if agent.is_template}
                <span class="px-2 py-0.5 text-xs font-medium bg-purple-100 text-purple-700 rounded-full">Template</span>
              {/if}
              {#if agent.is_public}
                <span class="px-2 py-0.5 text-xs font-medium bg-green-100 text-green-700 rounded-full">Public</span>
              {/if}
              {#if !agent.is_active}
                <span class="px-2 py-0.5 text-xs font-medium bg-gray-100 text-gray-500 rounded-full">Inactive</span>
              {/if}
            </div>

            <!-- Agent info -->
            <div class="flex items-start gap-3 mb-3">
              <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-sm font-bold shrink-0">
                {agent.name.charAt(0).toUpperCase()}
              </div>
              <div class="min-w-0 flex-1">
                <h3 class="font-semibold text-gray-900 truncate pr-16">{agent.name}</h3>
                <p class="text-xs text-gray-500 mt-0.5">
                  {agent.provider || 'Default'}{agent.model ? ` · ${agent.model}` : ''}
                </p>
              </div>
            </div>

            {#if agent.description}
              <p class="text-sm text-gray-600 line-clamp-2 mb-3">{agent.description}</p>
            {/if}

            {#if agent.persona}
              <p class="text-xs text-gray-400 italic line-clamp-1 mb-3">"{agent.persona}"</p>
            {/if}

            <!-- Tools -->
            {#if agent.tools.length > 0}
              <div class="flex flex-wrap gap-1 mb-3">
                {#each agent.tools.slice(0, 3) as tool}
                  <span class="px-2 py-0.5 text-xs bg-blue-50 text-blue-600 rounded">{tool}</span>
                {/each}
                {#if agent.tools.length > 3}
                  <span class="px-2 py-0.5 text-xs bg-gray-100 text-gray-500 rounded">+{agent.tools.length - 3}</span>
                {/if}
              </div>
            {/if}

            <!-- Actions -->
            <div class="flex items-center gap-2 pt-3 border-t border-gray-100">
              <a
                href="/agents/{agent.id}"
                class="flex-1 text-center px-3 py-1.5 text-sm font-medium text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
              >
                Edit
              </a>
              <button
                onclick={() => handleDuplicate(agent.id)}
                class="px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                title="Duplicate"
              >
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                </svg>
              </button>
              {#if deleteConfirm === agent.id}
                <button
                  onclick={() => handleDelete(agent.id)}
                  class="px-3 py-1.5 text-sm text-red-600 bg-red-50 rounded-lg font-medium"
                >
                  Confirm
                </button>
                <button
                  onclick={() => (deleteConfirm = null)}
                  class="px-3 py-1.5 text-sm text-gray-500 hover:bg-gray-100 rounded-lg"
                >
                  Cancel
                </button>
              {:else}
                <button
                  onclick={() => (deleteConfirm = agent.id)}
                  class="px-3 py-1.5 text-sm text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                  title="Delete"
                >
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              {/if}
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </main>
</div>
