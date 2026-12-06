<script>
  import { userStore } from '../stores/userStore';
  import { socketManager } from '../utils/socket';
  import { notifications } from '../stores/notificationStore';
  import { onMount } from 'svelte';

  export let onComplete = () => {};

  let userId = '';
  let isProcessing = false;

  onMount(() => {
    const socket = socketManager.getSocket();
    if (!socket) return;

    const onSuccess = (data) => {
      userStore.login(data.user_id, data.username, data.needs_name, data.class_label);
      notifications.success(`Hoş geldin, ${data.username}!`);
      isProcessing = false;
      onComplete();
    };

    const onError = (data) => {
      notifications.error(data.message);
      isProcessing = false;
      userStore.logout();
    };

    socket.on('login_success', onSuccess);
    socket.on('login_error', onError);

    return () => {
      socket.off('login_success', onSuccess);
      socket.off('login_error', onError);
    };
  });

  function handleSubmit() {
    const raw = userId.trim();
    if (!raw || !/^\d{5,6}$/.test(raw)) {
      notifications.warning('Lütfen öğretmeninizin verdiği 6 haneli giriş kodunu girin!');
      return;
    }

    isProcessing = true;
    socketManager.emit('login_user', { user_id: parseInt(raw, 10) });
  }

  function handleClose() {
    if (!isProcessing) {
      onComplete();
    }
  }
</script>

<!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
<div class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50" on:click={handleClose} on:keydown={(e) => e.key === 'Escape' && handleClose()} role="dialog" aria-modal="true" tabindex="-1">
  <!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
  <div class="card max-w-md w-full" on:click|stopPropagation on:keydown|stopPropagation role="document">
    <div class="text-center mb-6">
      <h2 class="text-3xl font-bold text-primary mb-2">Öğrenci Girişi</h2>
      <p class="text-gray-600">Öğretmeninizin verdiği tekil giriş kodunu girin</p>
    </div>

    <form on:submit|preventDefault={handleSubmit} class="space-y-4">
      <div>
        <label for="userId" class="block text-sm font-semibold text-gray-700 mb-2">
          Giriş Kodu
        </label>
        <!-- svelte-ignore a11y-autofocus -->
        <input
          id="userId"
          type="text"
          inputmode="numeric"
          bind:value={userId}
          disabled={isProcessing}
          placeholder="6 haneli giriş kodunuz"
          class="input w-full text-center text-xl font-mono font-bold tracking-widest"
          maxlength="6"
          autofocus
        />
      </div>

      <button
        type="submit"
        disabled={isProcessing}
        class="btn btn-primary w-full text-lg py-3 {isProcessing ? 'opacity-50 cursor-not-allowed' : ''}"
      >
        {isProcessing ? 'Kontrol ediliyor...' : 'Giriş Yap'}
      </button>
    </form>
  </div>
</div>
