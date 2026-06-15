<script lang="ts">
  import { onMount } from 'svelte';
  import { fetchProviders, type ProviderInfo } from '$lib/services/chat';

  let {
    selectedProvider = $bindable(''),
    selectedModel = $bindable(''),
  }: {
    selectedProvider: string;
    selectedModel: string;
  } = $props();

  let providers = $state<ProviderInfo[]>([]);
  let isOpen = $state(false);
  let isLoading = $state(true);

  const currentProvider = $derived(
    providers.find((p) => p.name === selectedProvider)
  );

  const displayName = $derived(() => {
    if (!selectedProvider) return 'Select Model';
    const provider = providers.find((p) => p.name === selectedProvider);
    const providerLabel = providerDisplayNames[selectedProvider] || selectedProvider;
    const modelLabel = selectedModel || provider?.default_model || 'default';
    return `${providerLabel} / ${modelLabel}`;
  });

  const providerDisplayNames: Record<string, string> = {
    openai: 'OpenAI',
    anthropic: 'Claude',
    gemini: 'Gemini',
    ollama: 'Ollama',
    openrouter: 'OpenRouter',
    azure: 'Azure OpenAI',
    custom: 'Custom API',
  };

  const providerIcons: Record<string, string> = {
    openai: '🟢',
    anthropic: '🟠',
    gemini: '🔵',
    ollama: '🦙',
    openrouter: '🌐',
    azure: '☁️',
    custom: '⚡',
  };

  onMount(async () => {
    providers = await fetchProviders();
    isLoading = false;

    // Auto-select first configured provider if none selected
    if (!selectedProvider) {
      const configured = providers.find((p) => p.configured);
      if (configured) {
        selectedProvider = configured.name;
        selectedModel = configured.default_model || '';
      }
    }
  });

  function selectProvider(name: string) {
    selectedProvider = name;
    const provider = providers.find((p) => p.name === name);
    selectedModel = provider?.default_model || '';
    isOpen = false;
  }

  function selectModel(model: string) {
    selectedModel = model;
    isOpen = false;
  }
</script>

<div class="relative">
  <button
    onclick={() => (isOpen = !isOpen)}
    class="flex items-center gap-2 px-3 py-1.5 text-xs font-medium text-gray-600 bg-gray-100 hover:bg-gray-200 rounded-lg border border-gray-200 transition-colors"
    disabled={isLoading}
  >
    {#if isLoading}
      <span class="w-3 h-3 border-2 border-gray-300 border-t-blue-500 rounded-full animate-spin"></span>
      <span>Loading...</span>
    {:else}
      <span>{providerIcons[selectedProvider] || '🤖'}</span>
      <span class="max-w-40 truncate">{displayName()}</span>
      <svg class="w-3 h-3 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
      </svg>
    {/if}
  </button>

  {#if isOpen}
    <div class="absolute top-full left-0 mt-1 z-50 bg-white border border-gray-200 rounded-xl shadow-xl min-w-72 max-h-96 overflow-y-auto">
      <!-- Provider list -->
      <div class="p-2">
        <p class="text-xs font-semibold text-gray-400 uppercase px-2 py-1">Providers</p>
        {#each providers as provider (provider.name)}
          <button
            onclick={() => selectProvider(provider.name)}
            disabled={!provider.configured}
            class="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-left transition-colors
              {selectedProvider === provider.name ? 'bg-blue-50 text-blue-700' : provider.configured ? 'hover:bg-gray-50 text-gray-700' : 'opacity-40 cursor-not-allowed text-gray-400'}"
          >
            <span class="text-base">{providerIcons[provider.name] || '🤖'}</span>
            <div class="flex-1 min-w-0">
              <span class="text-sm font-medium">{providerDisplayNames[provider.name] || provider.name}</span>
              {#if !provider.configured}
                <span class="ml-2 text-xs text-gray-400">Not configured</span>
              {/if}
            </div>
            {#if selectedProvider === provider.name}
              <svg class="w-4 h-4 text-blue-600" fill="currentColor" viewBox="0 0 20 20">
                <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd" />
              </svg>
            {/if}
          </button>
        {/each}
      </div>

      <!-- Model list for selected provider -->
      {#if currentProvider && currentProvider.models.length > 0}
        <div class="border-t p-2">
          <p class="text-xs font-semibold text-gray-400 uppercase px-2 py-1">Models</p>
          {#each currentProvider.models as model (model)}
            <button
              onclick={() => selectModel(model)}
              class="w-full flex items-center gap-2 px-3 py-1.5 rounded-lg text-left text-sm transition-colors
                {selectedModel === model ? 'bg-blue-50 text-blue-700' : 'hover:bg-gray-50 text-gray-600'}"
            >
              <span class="flex-1 font-mono text-xs">{model}</span>
              {#if selectedModel === model}
                <svg class="w-3.5 h-3.5 text-blue-600" fill="currentColor" viewBox="0 0 20 20">
                  <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd" />
                </svg>
              {/if}
            </button>
          {/each}
        </div>
      {/if}
    </div>

    <!-- Backdrop -->
    <button
      onclick={() => (isOpen = false)}
      class="fixed inset-0 z-40"
      aria-label="Close dropdown"
    ></button>
  {/if}
</div>
