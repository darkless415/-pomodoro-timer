const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('pomodoroAPI', {
    setAlwaysOnTop: (flag) => ipcRenderer.send('set-always-on-top', flag),
    sendNotification: (title, body) => ipcRenderer.send('send-notification', { title, body }),
});
