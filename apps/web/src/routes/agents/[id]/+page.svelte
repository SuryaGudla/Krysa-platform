<script lang="ts">
  import { page } from '$app/stores';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { getAgent, updateAgent, deleteAgent, listAvailableTools } from '$lib/services/agents';
  import { fetchProviders, type ProviderInfo } from '$lib/services/chat';
  import type { Agent, AgentUpdate, AvailableTool } from '$lib/types/agent';

  let agentId = $derived($page.params.id as string);
  let isLoading = $state(true);
  let isSaving = $state(false);
  let error = $state('');
  let success = $state('');
  let providers = $state<ProviderInfo[]>([]);
  let availableTools = $state<AvailableTool[]>([]);
  let activeSection = $state<'basic' | 'persona' | 'config' | 'tools'>('basic');

  // Form state
  let name = $state('');
  let description = $state('');
  let persona = $state('');
  let systemPrompt = $state('');
  let instructions = $state('');
  let provider = $state('');
  let model = $state('');
  let temperature = $state(0.7);
  let maxTokens = $state(4096);
  let topP = $state(1.0);
  let selectedTools = $state<string[]>([]);
  let isTemplate = $state(false);
  let isPublic = $state(false);
  let isActive = $state(true);

  const currentProviderModels = $derived(
    providers.find((p) => p.name === provider)?.models ?? []
  );

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }

    try {
      const [agent, providersList, tools] = await Promise.all([
        getAgent(agentId),
        fetchProviders(),
        listAvailableTools(),
      ]);
      providers = providersList;
      availableTools = tools;
      populateForm(agent);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load agent';
    } finally {
      isLoading = false;
    }
  });

  function populateForm(agent: Agent) {
    name = agent.name;
    description = agent.description;
    persona = agent.persona;
    systemPrompt = agent.system_prompt;
    instructions = agent.instructions;
    provider = agent.provider;
    model = agent.model;
    temperature = agent.temperature;
    maxTokens = agent.max_tokens;
    topP = agent.top_p;
    selectedTools = [...agent.tools];
    isTemplate = agent.is_template;
    isPublic = agent.is_public;
    isActive = agent.is_active;
  }

  function toggleTool(toolId: string) {
    if (selectedTools.includes(toolId)) {
      selectedTools = selectedTools.filter((t) => t !== toolId);
    } else {
      selectedTools = [...selectedTools, toolId];
    }
  }

  async function handleSave() {
    if (!name.trim()) { error = 'Agent name is required'; return; }
    error = '';
    success = '';
    isSaving = true;

    const data: AgentUpdate = {
      name: name.trim(),
      description,
      persona,
      system_prompt: systemPrompt,
      instructions,
      provider,
      model,
      temperature,
      max_tokens: maxTokens,
      top_p: topP,
      tools: selectedTools,
      is_template: isTemplate,
      is_public: isPublic,
      is_active: isActive,
    };

    try {
      await updateAgent(agentId, data);
      success = 'Agent saved successfully';
      setTimeout(() => (success = ''), 3000);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to save';
    } finally {
      isSaving = false;
    }
  }

  async function handleDelete() {
    if (!confirm('Are you sure you want to delete this agent?')) return;
    try {
      await deleteAgent(agentId);
      goto('/agents');
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }
</script>

<svelte:head>
  <title>{name || 'Edit Agent'} - Krysa AI</title>
</svelte:head>

<div class="min-h-screen bg-gray-50">
  <!-- Header -->
  <header class="bg-white border-b px-6 py-4 flex items-center justify-between sticky top-0 z-10">
    <div class="flex items-center gap-4">
      <a href="/agents" class="text-gray-500 hover:text-gray-700">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
        </svg>
      </a>
      <h1 class="text-xl font-bold text-gray-900">Edit Agent</h1>
    </div>
    <div class="flex items-center gap-3">
      <button
        onclick={handleDelete}
        class="px-4 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
      >
        Delete
      </button>
      <button
        onclick={handleSave}
        disabled={isSaving || !name.trim()}
        class="flex items-center gap-2 px-5 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
      >
        {#if isSaving}
          <span class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
        {/if}
        Save Changes
      </button>
    </div>
  </header>

  {#if isLoading}
    <div class="flex items-center justify-center py-20">
      <div class="w-8 h-8 border-4 border-gray-200 border-t-blue-500 rounded-full animate-spin"></div>
    </div>
  {:else}
    <main class="max-w-5xl mx-auto px-6 py-8">
      {#if error}
        <div class="mb-6 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">{error}</div>
      {/if}
      {#if success}
        <div class="mb-6 p-4 bg-green-50 border border-green-200 text-green-700 rounded-lg text-sm">{success}</div>
      {/if}

      <!-- Section Navigation -->
      <div class="flex gap-1 bg-gray-100 rounded-lg p-1 mb-6">
        {#each [['basic', 'Basic Info'], ['persona', 'Persona & Prompts'], ['config', 'Configuration'], ['tools', 'Tools']] as [key, label]}
          <button
            onclick={() => (activeSection = key as typeof activeSection)}
            class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors {activeSection === key ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'}"
          >
            {label}
          </button>
        {/each}
      </div>

      <div class="bg-white rounded-xl border border-gray-200 p-6">
        {#if activeSection === 'basic'}
          <div class="space-y-5">
            <div>
              <label for="name" class="block text-sm font-medium text-gray-700 mb-1">Agent Name *</label>
              <input id="name" type="text" bind:value={name} class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label for="description" class="block text-sm font-medium text-gray-700 mb-1">Description</label>
              <textarea id="description" bind:value={description} rows={3} class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"></textarea>
            </div>
            <div class="flex gap-4 flex-wrap">
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" bind:checked={isActive} class="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                <span class="text-sm text-gray-700">Active</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" bind:checked={isTemplate} class="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                <span class="text-sm text-gray-700">Template</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" bind:checked={isPublic} class="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                <span class="text-sm text-gray-700">Public</span>
              </label>
            </div>
          </div>

        {:else if activeSection === 'persona'}
          <div class="space-y-5">
            <div>
              <label for="persona" class="block text-sm font-medium text-gray-700 mb-1">Persona</label>
              <input id="persona" type="text" bind:value={persona} placeholder="Short persona description" class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label for="system-prompt" class="block text-sm font-medium text-gray-700 mb-1">System Prompt</label>
              <textarea id="system-prompt" bind:value={systemPrompt} rows={8} placeholder="You are..." class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm font-mono resize-y focus:outline-none focus:ring-2 focus:ring-blue-500"></textarea>
            </div>
            <div>
              <label for="instructions" class="block text-sm font-medium text-gray-700 mb-1">Additional Instructions</label>
              <textarea id="instructions" bind:value={instructions} rows={5} placeholder="Additional guidelines..." class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm font-mono resize-y focus:outline-none focus:ring-2 focus:ring-blue-500"></textarea>
            </div>
          </div>

        {:else if activeSection === 'config'}
          <div class="space-y-5">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <label for="provider" class="block text-sm font-medium text-gray-700 mb-1">AI Provider</label>
                <select id="provider" bind:value={provider} class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                  <option value="">Default</option>
                  {#each providers.filter((p) => p.configured) as p}
                    <option value={p.name}>{p.name}</option>
                  {/each}
                </select>
              </div>
              <div>
                <label for="model" class="block text-sm font-medium text-gray-700 mb-1">Model</label>
                {#if currentProviderModels.length > 0}
                  <select id="model" bind:value={model} class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                    <option value="">Default</option>
                    {#each currentProviderModels as m}
                      <option value={m}>{m}</option>
                    {/each}
                  </select>
                {:else}
                  <input id="model" type="text" bind:value={model} placeholder="Model name" class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                {/if}
              </div>
            </div>
            <div>
              <label for="temperature" class="block text-sm font-medium text-gray-700 mb-1">Temperature: {temperature.toFixed(1)}</label>
              <input id="temperature" type="range" min="0" max="2" step="0.1" bind:value={temperature} class="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600" />
              <div class="flex justify-between text-xs text-gray-400 mt-1">
                <span>Precise (0)</span><span>Balanced (0.7)</span><span>Creative (2)</span>
              </div>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <label for="max-tokens" class="block text-sm font-medium text-gray-700 mb-1">Max Tokens</label>
                <input id="max-tokens" type="number" bind:value={maxTokens} min={256} max={128000} class="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
              </div>
              <div>
                <label for="top-p" class="block text-sm font-medium text-gray-700 mb-1">Top P: {topP.toFixed(2)}</label>
                <input id="top-p" type="range" min="0" max="1" step="0.05" bind:value={topP} class="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600" />
              </div>
            </div>
          </div>

        {:else if activeSection === 'tools'}
          <div>
            <p class="text-sm text-gray-600 mb-4">Assign tools this agent can use.</p>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
              {#each availableTools as tool (tool.id)}
                <button
                  onclick={() => toggleTool(tool.id)}
                  class="flex items-start gap-3 p-4 rounded-lg border transition-all text-left {selectedTools.includes(tool.id) ? 'border-blue-400 bg-blue-50' : 'border-gray-200 hover:border-gray-300'}"
                >
                  <div class="w-5 h-5 rounded border flex items-center justify-center shrink-0 mt-0.5 {selectedTools.includes(tool.id) ? 'bg-blue-600 border-blue-600' : 'border-gray-300'}">
                    {#if selectedTools.includes(tool.id)}
                      <svg class="w-3 h-3 text-white" fill="currentColor" viewBox="0 0 20 20">
                        <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd" />
                      </svg>
                    {/if}
                  </div>
                  <div>
                    <span class="text-sm font-medium text-gray-900">{tool.name}</span>
                    <p class="text-xs text-gray-500 mt-0.5">{tool.description}</p>
                  </div>
                </button>
              {/each}
            </div>
            {#if selectedTools.length > 0}
              <p class="text-xs text-gray-500 mt-4">{selectedTools.length} tool{selectedTools.length > 1 ? 's' : ''} selected</p>
            {/if}
          </div>
        {/if}
      </div>
    </main>
  {/if}
</div>
