import { writable } from 'svelte/store';

function createUserStore() {
  const { subscribe, set, update } = writable({
    userId: null,
    username: null,
    needsName: false,
    classLabel: null,
    isLoggedIn: false
  });

  return {
    subscribe,
    set,
    update,

    login: (userId, username, needsName = false, classLabel = null) => {
      const userData = {
        userId,
        username,
        needsName: Boolean(needsName),
        classLabel: classLabel || null,
        isLoggedIn: true
      };
      set(userData);
      localStorage.setItem('lugatoz_user', JSON.stringify(userData));
    },

    claimName: (username) => {
      update((state) => {
        const next = { ...state, username, needsName: false };
        localStorage.setItem('lugatoz_user', JSON.stringify(next));
        return next;
      });
    },

    logout: () => {
      set({
        userId: null,
        username: null,
        needsName: false,
        classLabel: null,
        isLoggedIn: false
      });
      localStorage.removeItem('lugatoz_user');
    },

    loadFromStorage: () => {
      const stored = localStorage.getItem('lugatoz_user');
      if (stored) {
        try {
          const userData = JSON.parse(stored);
          if (userData && userData.userId) {
            const normalized = {
              userId: userData.userId,
              username: userData.username || '',
              needsName: Boolean(userData.needsName),
              classLabel: userData.classLabel || null,
              isLoggedIn: true
            };
            set(normalized);
            return normalized;
          }
        } catch (e) {
          localStorage.removeItem('lugatoz_user');
        }
      }
      return null;
    },

    updateUsername: (newUsername) => {
      update((state) => {
        const newState = { ...state, username: newUsername, needsName: false };
        localStorage.setItem('lugatoz_user', JSON.stringify(newState));
        return newState;
      });
    }
  };
}

export const userStore = createUserStore();
