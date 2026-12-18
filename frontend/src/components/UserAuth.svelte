<script>
  import { userStore } from '../stores/userStore';
  import { socketManager } from '../utils/socket';
  import { notifications } from '../stores/notificationStore';
  import { onMount, onDestroy } from 'svelte';

  export let onComplete = () => {};

  let mode = 'login'; // 'login' or 'register'
  let username = '';
  let userId = '';
  let isProcessing = false;
  let timeoutId = null;

  function onRegisterSuccess(data) {
    if (timeoutId) clearTimeout(timeoutId);
    userStore.login(data.user_id, data.username, false, data.class_label);
    notifications.success(`Hoş geldin, ${data.username}! ID: ${data.user_id}`);
    isProcessing = false;
    onComplete();
  }

  function onRegisterError(data) {
    if (timeoutId) clearTimeout(timeoutId);
    notifications.error(data.message);
    isProcessing = false;
  }

  function onLoginSuccess(data) {
    if (timeoutId) clearTimeout(timeoutId);
    userStore.login(data.user_id, data.username, data.needs_name, data.class_label);
    notifications.success(`Tekrar hoş geldin, ${data.username}!`);
    isProcessing = false;
    onComplete();
  }

  function onLoginError(data) {
    if (timeoutId) clearTimeout(timeoutId);
    notifications.error(data.message);
    isProcessing = false;
    userStore.logout();
  }

  onMount(() => {
    socketManager.on('register_success', onRegisterSuccess);
    socketManager.on('register_error', onRegisterError);
    socketManager.on('login_success', onLoginSuccess);
    socketManager.on('login_error', onLoginError);
  });

  onDestroy(() => {
    if (timeoutId) clearTimeout(timeoutId);
    socketManager.off('register_success', onRegisterSuccess);
    socketManager.off('register_error', onRegisterError);
    socketManager.off('login_success', onLoginSuccess);
    socketManager.off('login_error', onLoginError);
  });

  function startProcessingTimeout() {
    if (timeoutId) clearTimeout(timeoutId);
    timeoutId = setTimeout(() => {
      if (isProcessing) {
        isProcessing = false;
        notifications.error('Sunucudan yanıt alınamadı. Lütfen tekrar deneyin.');
      }
    }, 8000);
  }

  function handleSubmit() {
    if (mode === 'register') {
      if (!username.trim() || username.trim().length < 3) {
        notifications.warning('Kullanıcı adı en az 3 karakter olmalıdır!');
        return;
      }

      isProcessing = true;
      startProcessingTimeout();
      socketManager.emit('register_user', { username: username.trim() });
    } else {
      const raw = userId.trim();
      if (!raw || !/^\d{5,6}$/.test(raw)) {
        notifications.warning('Geçerli bir kullanıcı ID girin (5 veya 6 basamaklı).');
        return;
      }

      isProcessing = true;
      startProcessingTimeout();
      socketManager.emit('login_user', { user_id: parseInt(raw, 10) });
    }
  }

  function switchMode() {
    mode = mode === 'login' ? 'register' : 'login';
    username = '';
    userId = '';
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
      <h2 class="text-3xl font-bold text-primary mb-2">
        {mode === 'register' ? 'Hesap Oluştur' : 'Giriş Yap'}
      </h2>
      <p class="text-gray-600">
        {mode === 'register'
          ? 'İstatistiklerinizi takip etmek için hesap oluşturun'
          : 'Hesabınıza giriş yapın'}
      </p>
    </div>

    <form on:submit|preventDefault={handleSubmit} class="space-y-4">
      {#if mode === 'register'}
        <div>
          <label for="username" class="block text-sm font-semibold text-gray-700 mb-2">
            Kullanıcı Adı
          </label>
          <!-- svelte-ignore a11y-autofocus -->
          <input
            id="username"
            type="text"
            bind:value={username}
            disabled={isProcessing}
            placeholder="Kullanıcı adınızı girin"
            class="input w-full"
            maxlength="50"
            autofocus
          />
          <p class="text-xs text-gray-500 mt-1">En az 3 karakter — Kayıt olduktan sonra size bir ID verilecek</p>
        </div>
      {:else}
        <div>
          <label for="userId" class="block text-sm font-semibold text-gray-700 mb-2">
            Kullanıcı ID
          </label>
          <!-- svelte-ignore a11y-autofocus -->
          <input
            id="userId"
            type="text"
            inputmode="numeric"
            bind:value={userId}
            disabled={isProcessing}
            placeholder="Kullanıcı ID'nizi girin"
            class="input w-full"
            maxlength="6"
            autofocus
          />
          <p class="text-xs text-gray-500 mt-1">Hesap oluştururken aldığınız ID numarası</p>
        </div>
      {/if}

      <button
        type="submit"
        disabled={isProcessing}
        class="btn btn-primary w-full text-lg py-3 {isProcessing ? 'opacity-50 cursor-not-allowed' : ''}"
      >
        {#if isProcessing}
          İşleniyor...
        {:else}
          {mode === 'register' ? 'Hesap Oluştur' : 'Giriş Yap'}
        {/if}
      </button>
    </form>

    <div class="mt-6 text-center">
      <button
        on:click={switchMode}
        disabled={isProcessing}
        class="text-primary hover:underline font-semibold"
      >
        {mode === 'register' ? 'Zaten hesabınız var mı? Giriş yapın' : 'Hesabınız yok mu? Kayıt olun'}
      </button>
    </div>

    <div class="mt-4 text-center">
      <button
        on:click={handleClose}
        disabled={isProcessing}
        class="text-gray-500 hover:underline text-sm"
      >
        Misafir olarak devam et
      </button>
    </div>
  </div>
</div>
