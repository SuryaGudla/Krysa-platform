<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import type { KnowledgeCollection, KnowledgeDocument, SearchResult } from '$lib/types/knowledge';
  import {
    listCollections, createCollection, deleteCollection,
    listDocuments, uploadDocument, crawlUrl, deleteDocument,
    searchCollection,
  } from '$lib/services/knowledge';

  // State
  let collections = $state<KnowledgeCollection[]>([]);
  let activeCollection = $state<KnowledgeCollection | null>(null);
  let documents = $state<KnowledgeDocument[]>([]);
  let searchResults = $state<SearchResult[]>([]);
  let isLoading = $state(true);
  let error = $state('');
  let success = $state('');

  // Forms
  let showCreateForm = $state(false);
  let newName = $state('');
  let newDesc = $state('');
  let showUrlForm = $state(false);
  let crawlUrlValue = $state('');
  let crawlMaxPages = $state(1);
  let isUploading = $state(false);
  let isCrawling = $state(false);

  // Search
  let searchQuery = $state('');
  let isSearching = $state(false);
  let useHybrid = $state(false);

  // Drag and drop
  let isDragging = $state(false);

  const sourceTypeIcons: Record<string, string> = {
    pdf: '📄', docx: '📝', txt: '📃', csv: '📊', url: '🌐', website: '🕸️',
  };

  const statusColors: Record<string, string> = {
    pending: 'bg-yellow-100 text-yellow-700',
    processing: 'bg-blue-100 text-blue-700',
    completed: 'bg-green-100 text-green-700',
    failed: 'bg-red-100 text-red-700',
  };

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }
    await loadCollections();
  });

  async function loadCollections() {
    isLoading = true;
    try {
      collections = await listCollections();
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load';
    } finally {
      isLoading = false;
    }
  }

  async function selectCollection(c: KnowledgeCollection) {
    activeCollection = c;
    searchResults = [];
    searchQuery = '';
    try {
      documents = await listDocuments(c.id);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load documents';
    }
  }

  async function handleCreateCollection() {
    if (!newName.trim()) return;
    try {
      const c = await createCollection({ name: newName.trim(), description: newDesc });
      collections = [c, ...collections];
      showCreateForm = false;
      newName = '';
      newDesc = '';
      success = 'Collection created';
      setTimeout(() => (success = ''), 3000);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to create';
    }
  }

  async function handleDeleteCollection(id: string) {
    if (!confirm('Delete this collection and all its documents?')) return;
    try {
      await deleteCollection(id);
      collections = collections.filter((c) => c.id !== id);
      if (activeCollection?.id === id) {
        activeCollection = null;
        documents = [];
      }
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }

  async function handleFileUpload(files: FileList | null) {
    if (!files || !activeCollection) return;
    isUploading = true;
    error = '';
    try {
      for (const file of Array.from(files)) {
        const doc = await uploadDocument(activeCollection.id, file);
        documents = [doc, ...documents];
      }
      success = `${files.length} file(s) uploaded`;
      setTimeout(() => (success = ''), 3000);
      // Refresh collection counts
      await loadCollections();
      const updated = collections.find((c) => c.id === activeCollection!.id);
      if (updated) activeCollection = updated;
    } catch (e) {
      error = e instanceof Error ? e.message : 'Upload failed';
    } finally {
      isUploading = false;
    }
  }

  async function handleCrawl() {
    if (!crawlUrlValue.trim() || !activeCollection) return;
    isCrawling = true;
    error = '';
    try {
      const doc = await crawlUrl(activeCollection.id, crawlUrlValue.trim(), crawlMaxPages);
      documents = [doc, ...documents];
      crawlUrlValue = '';
      showUrlForm = false;
      success = 'URL processed';
      setTimeout(() => (success = ''), 3000);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Crawl failed';
    } finally {
      isCrawling = false;
    }
  }

  async function handleDeleteDoc(id: string) {
    try {
      await deleteDocument(id);
      documents = documents.filter((d) => d.id !== id);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to delete';
    }
  }

  async function handleSearch() {
    if (!searchQuery.trim() || !activeCollection) return;
    isSearching = true;
    error = '';
    try {
      const res = await searchCollection(activeCollection.id, searchQuery.trim(), { hybrid: useHybrid });
      searchResults = res.results;
    } catch (e) {
      error = e instanceof Error ? e.message : 'Search failed';
    } finally {
      isSearching = false;
    }
  }

  function handleDrop(e: DragEvent) {
    e.preventDefault();
    isDragging = false;
    handleFileUpload(e.dataTransfer?.files ?? null);
  }

  function formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  }
</script>

<svelte:head>
  <title>Knowledge Base - Krysa AI</title>
</svelte:head>

<div class="min-h-screen bg-gray-50 flex">
  <!-- Sidebar: Collections -->
  <aside class="w-72 bg-white border-r flex flex-col h-screen sticky top-0">
    <div class="p-4 border-b flex items-center justify-between">
      <div class="flex items-center gap-2">
        <a href="/dashboard" class="text-gray-400 hover:text-gray-600" aria-label="Back">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" /></svg>
        </a>
        <h2 class="font-semibold text-gray-900 text-sm">Knowledge Base</h2>
      </div>
      <button onclick={() => (showCreateForm = !showCreateForm)} class="p-1.5 hover:bg-gray-100 rounded-lg" title="New collection">
        <svg class="w-4 h-4 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" /></svg>
      </button>
    </div>

    {#if showCreateForm}
      <div class="p-3 border-b bg-gray-50">
        <input type="text" bind:value={newName} placeholder="Collection name" class="w-full px-3 py-1.5 border rounded-lg text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
        <input type="text" bind:value={newDesc} placeholder="Description (optional)" class="w-full px-3 py-1.5 border rounded-lg text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
        <div class="flex gap-2">
          <button onclick={handleCreateCollection} disabled={!newName.trim()} class="px-3 py-1 bg-blue-600 text-white text-xs rounded-lg hover:bg-blue-700 disabled:opacity-50">Create</button>
          <button onclick={() => (showCreateForm = false)} class="px-3 py-1 text-xs text-gray-500 hover:bg-gray-100 rounded-lg">Cancel</button>
        </div>
      </div>
    {/if}

    <div class="flex-1 overflow-y-auto p-2">
      {#if collections.length === 0 && !isLoading}
        <p class="text-center text-gray-400 text-xs py-8">No collections yet</p>
      {/if}
      {#each collections as c (c.id)}
        <div
          onclick={() => selectCollection(c)}
          class="px-3 py-2.5 rounded-lg mb-1 cursor-pointer group transition-colors {activeCollection?.id === c.id ? 'bg-blue-50 border border-blue-200' : 'hover:bg-gray-50'}"
          role="button"
          tabindex="0"
          onkeydown={(e) => { if (e.key === 'Enter') selectCollection(c); }}
        >
          <div class="flex items-center justify-between">
            <span class="text-sm font-medium text-gray-900 truncate">{c.name}</span>
            <button
              onclick={(e) => { e.stopPropagation(); handleDeleteCollection(c.id); }}
              class="p-1 text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
              title="Delete"
            >
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
            </button>
          </div>
          <p class="text-xs text-gray-400 mt-0.5">{c.document_count} docs · {c.chunk_count} chunks</p>
        </div>
      {/each}
    </div>
  </aside>

  <!-- Main Content -->
  <main class="flex-1 p-6 overflow-y-auto">
    {#if error}
      <div class="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">{error}</div>
    {/if}
    {#if success}
      <div class="mb-4 p-3 bg-green-50 border border-green-200 text-green-700 rounded-lg text-sm">{success}</div>
    {/if}

    {#if !activeCollection}
      <div class="flex items-center justify-center h-full">
        <div class="text-center max-w-sm">
          <div class="w-16 h-16 mx-auto mb-4 bg-orange-100 rounded-2xl flex items-center justify-center">
            <svg class="w-8 h-8 text-orange-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" /></svg>
          </div>
          <h2 class="text-lg font-semibold text-gray-900 mb-2">Select a Collection</h2>
          <p class="text-sm text-gray-500">Choose a collection from the sidebar or create a new one to start adding documents.</p>
        </div>
      </div>
    {:else}
      <!-- Collection Header -->
      <div class="mb-6">
        <h1 class="text-2xl font-bold text-gray-900">{activeCollection.name}</h1>
        {#if activeCollection.description}
          <p class="text-sm text-gray-500 mt-1">{activeCollection.description}</p>
        {/if}
        <div class="flex items-center gap-4 mt-2 text-xs text-gray-400">
          <span>{activeCollection.document_count} documents</span>
          <span>{activeCollection.chunk_count} chunks</span>
        </div>
      </div>

      <!-- Search -->
      <div class="bg-white rounded-xl border p-4 mb-6">
        <div class="flex gap-2">
          <input
            type="text"
            bind:value={searchQuery}
            placeholder="Search this collection..."
            onkeydown={(e) => { if (e.key === 'Enter') handleSearch(); }}
            class="flex-1 px-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <label class="flex items-center gap-1.5 px-3 text-xs text-gray-500 cursor-pointer">
            <input type="checkbox" bind:checked={useHybrid} class="w-3.5 h-3.5 rounded" />
            Hybrid
          </label>
          <button
            onclick={handleSearch}
            disabled={!searchQuery.trim() || isSearching}
            class="px-5 py-2.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {isSearching ? '...' : 'Search'}
          </button>
        </div>
      </div>

      <!-- Search Results -->
      {#if searchResults.length > 0}
        <div class="mb-6">
          <h3 class="text-sm font-semibold text-gray-700 mb-3">Results ({searchResults.length})</h3>
          <div class="space-y-3">
            {#each searchResults as r, i (r.chunk_id)}
              <div class="bg-white rounded-xl border p-4">
                <div class="flex items-center justify-between mb-2">
                  <div class="flex items-center gap-2">
                    <span class="text-xs font-mono text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">[{i + 1}]</span>
                    <span class="text-xs text-gray-500">{r.document_name}</span>
                    {#if r.page_number}
                      <span class="text-xs text-gray-400">· page {r.page_number}</span>
                    {/if}
                  </div>
                  <span class="text-xs font-mono text-green-600 bg-green-50 px-2 py-0.5 rounded">{(r.score * 100).toFixed(1)}%</span>
                </div>
                <p class="text-sm text-gray-700 whitespace-pre-wrap line-clamp-4">{r.content}</p>
              </div>
            {/each}
          </div>
        </div>
      {/if}

      <!-- Upload Zone -->
      <div
        ondragover={(e) => { e.preventDefault(); isDragging = true; }}
        ondragleave={() => (isDragging = false)}
        ondrop={handleDrop}
        class="border-2 border-dashed rounded-xl p-8 mb-6 text-center transition-colors {isDragging ? 'border-blue-400 bg-blue-50' : 'border-gray-200 bg-white'}"
      >
        {#if isUploading}
          <div class="w-6 h-6 mx-auto border-4 border-gray-200 border-t-blue-500 rounded-full animate-spin mb-3"></div>
          <p class="text-sm text-gray-600">Processing...</p>
        {:else}
          <svg class="w-10 h-10 mx-auto text-gray-300 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" /></svg>
          <p class="text-sm text-gray-600 mb-1">Drag & drop files here</p>
          <p class="text-xs text-gray-400 mb-3">PDF, DOCX, TXT, CSV — max 50MB</p>
          <label class="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 cursor-pointer transition-colors">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" /></svg>
            Browse Files
            <input type="file" accept=".pdf,.docx,.txt,.csv" multiple class="hidden" onchange={(e) => handleFileUpload((e.target as HTMLInputElement).files)} />
          </label>
        {/if}
      </div>

      <!-- URL Crawl -->
      <div class="bg-white rounded-xl border p-4 mb-6">
        {#if showUrlForm}
          <div class="flex gap-2 items-end">
            <div class="flex-1">
              <label for="crawl-url" class="block text-xs text-gray-500 mb-1">URL to crawl</label>
              <input id="crawl-url" type="url" bind:value={crawlUrlValue} placeholder="https://example.com" class="w-full px-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div class="w-24">
              <label for="max-pages" class="block text-xs text-gray-500 mb-1">Pages</label>
              <input id="max-pages" type="number" bind:value={crawlMaxPages} min={1} max={50} class="w-full px-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <button onclick={handleCrawl} disabled={!crawlUrlValue.trim() || isCrawling} class="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50">
              {isCrawling ? '...' : 'Crawl'}
            </button>
            <button onclick={() => (showUrlForm = false)} class="px-3 py-2 text-sm text-gray-500 hover:bg-gray-100 rounded-lg">Cancel</button>
          </div>
        {:else}
          <button onclick={() => (showUrlForm = true)} class="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700 font-medium">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" /></svg>
            Add URL / Crawl Website
          </button>
        {/if}
      </div>

      <!-- Documents List -->
      <div>
        <h3 class="text-sm font-semibold text-gray-700 mb-3">Documents ({documents.length})</h3>
        {#if documents.length === 0}
          <p class="text-center text-gray-400 text-sm py-8">No documents yet. Upload files or crawl URLs above.</p>
        {:else}
          <div class="space-y-2">
            {#each documents as doc (doc.id)}
              <div class="bg-white rounded-lg border px-4 py-3 flex items-center justify-between group hover:shadow-sm transition-shadow">
                <div class="flex items-center gap-3 min-w-0">
                  <span class="text-lg">{sourceTypeIcons[doc.source_type] || '📄'}</span>
                  <div class="min-w-0">
                    <p class="text-sm font-medium text-gray-900 truncate">{doc.filename}</p>
                    <div class="flex items-center gap-2 text-xs text-gray-400">
                      <span>{doc.source_type.toUpperCase()}</span>
                      <span>·</span>
                      <span>{formatBytes(doc.file_size)}</span>
                      {#if doc.chunk_count > 0}
                        <span>·</span>
                        <span>{doc.chunk_count} chunks</span>
                      {/if}
                    </div>
                  </div>
                </div>
                <div class="flex items-center gap-2">
                  <span class="px-2 py-0.5 text-xs rounded-full {statusColors[doc.status]}">{doc.status}</span>
                  {#if doc.error_message}
                    <span class="text-xs text-red-400 max-w-32 truncate" title={doc.error_message}>{doc.error_message}</span>
                  {/if}
                  <button
                    onclick={() => handleDeleteDoc(doc.id)}
                    class="p-1 text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
                    title="Delete"
                  >
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                  </button>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {/if}
  </main>
</div>
