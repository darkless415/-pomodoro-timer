/**
 * ============================================================
 *  番茄钟 - Electron 主进程 (Main Process)
 * ============================================================
 *
 * 【主进程 vs 渲染进程】
 *  Electron 应用分为两个进程：
 *   - 主进程 (本文件)    → 负责创建窗口、调用系统级 API（通知、置顶等）
 *   - 渲染进程 (renderer/) → 负责界面显示、HTML/CSS/JS 交互
 *   两者通过 IPC (进程间通信) 对话。渲染进程不能直接操作系统，
 *   需要通过主进程中转，这就是 preload.js 桥接的作用。
 */

// ──────────────────────────────────────────
// 1. 导入依赖
// ──────────────────────────────────────────

// app:           控制整个 Electron 应用的生命周期（启动、退出、激活等）
// BrowserWindow: 创建和管理系统原生窗口的构造函数
// ipcMain:       主进程端 IPC 监听器，接收渲染进程发来的消息
// Notification:  系统原生通知 API（Windows 右下角弹窗）
const { app, BrowserWindow, ipcMain, Notification } = require('electron');

// path: Node.js 路径工具，用于拼接绝对路径，确保跨平台兼容
const path = require('path');

// ──────────────────────────────────────────
// 2. 全局变量
// ──────────────────────────────────────────

// 保存主窗口的引用。
// 必须用 let 而不是 const，因为窗口在 app 准备就绪后才创建。
// 如果不持有引用，窗口可能会被垃圾回收回收掉，导致窗口消失。
let mainWindow;

// ──────────────────────────────────────────
// 3. 创建主窗口
// ──────────────────────────────────────────

/**
 * createWindow() — 创建并配置应用的主窗口
 *
 * 调用时机：app.whenReady() 触发后（Electron 初始化完毕）
 */
function createWindow() {
    // 实例化 BrowserWindow，传入配置对象
    mainWindow = new BrowserWindow({
        // ── 窗口尺寸 ──
        width: 440,          // 宽度 px（适配番茄钟 UI 布局）
        height: 620,         // 高度 px

        // ── 窗口行为 ──
        resizable: false,    // 禁止拖拽改变窗口大小（保证 UI 不被拉伸变形）
        frame: true,         // 保留系统标题栏（关闭、最小化按钮；false = 无边框）
        center: true,        // 启动时自动居中到屏幕正中央

        // ── 窗口外观 ──
        title: '🍅 番茄钟 - Pomodoro',  // 标题栏显示的文字
        backgroundColor: '#0f0f1a',      // 窗口背景色（在页面加载前短暂显示，避免白屏闪烁）

        // ── 安全与权限（Web 安全最佳实践）──
        webPreferences: {
            // preload 脚本：在渲染进程加载前执行，建立安全的 API 桥接
            // __dirname 是当前文件所在目录的绝对路径
            preload: path.join(__dirname, 'preload.js'),

            // contextIsolation: true  → 渲染进程和 preload 的运行环境隔离
            //   防止网页中的恶意脚本通过原型链攻击访问 Node.js API
            contextIsolation: true,

            // nodeIntegration: false → 渲染进程不能直接 require Node 模块
            //   强制所有系统交互通过 preload → ipcMain 的安全通道
            nodeIntegration: false,
        },
    });

    // 加载界面文件
    // path.join 会自动处理 '/' 和 '\' 的差异，保证 Windows/Mac/Linux 都正确
    mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));

    // 阻止 HTML 中 <title> 标签覆盖窗口标题
    // 保持标题始终为 '🍅 番茄钟 - Pomodoro'
    mainWindow.on('page-title-updated', (e) => e.preventDefault());
}

// ──────────────────────────────────────────
// 4. IPC 通信处理（渲染进程 → 主进程）
// ──────────────────────────────────────────

/**
 * 【通道 1】set-always-on-top — 窗口置顶开关
 *
 * 流程：
 *  渲染进程中用户点击"📌 置顶"复选框
 *    → preload.js 暴露的 pomodoroAPI.setAlwaysOnTop(true/false)
 *    → ipcRenderer.send('set-always-on-top', flag)
 *    → 主进程这里收到，调用系统 API 设置置顶
 */
ipcMain.on('set-always-on-top', (_event, flag) => {
    // 先判断窗口是否存在（可能在窗口关闭后收到延迟消息）
    if (mainWindow) {
        // setAlwaysOnTop(true)  → 窗口始终浮在其他窗口上方
        // setAlwaysOnTop(false) → 恢复正常层级
        mainWindow.setAlwaysOnTop(flag);
    }
});

/**
 * 【通道 2】send-notification — 发送系统原生通知
 *
 * 流程：
 *  计时结束时渲染进程调用
 *    → preload.js 暴露的 pomodoroAPI.sendNotification(title, body)
 *    → 主进程收到后，创建系统级通知弹窗
 *
 * 与前端 toast 的区别：
 *  前端 toast 只在窗口可见时才能看到
 *  系统通知即使窗口最小化/被遮挡也能看到（Windows 右下角弹出）
 */
ipcMain.on('send-notification', (_event, { title, body }) => {
    // Notification.isSupported() 检查系统是否支持通知
    // （Windows 10+ / macOS / 主流 Linux 桌面环境都支持）
    if (Notification.isSupported()) {
        const notif = new Notification({
            title,           // 通知标题，如 "🍅 番茄完成！"
            body,            // 通知正文，如 "一个番茄时间结束，休息一下吧~"
            silent: false,   // false = 播放系统默认提示音；true = 静默
            urgency: 'normal', // 'normal' | 'critical' | 'low'
        });

        // 点击通知的回调：把番茄钟窗口唤出到最前面
        notif.on('click', () => {
            if (mainWindow) {
                mainWindow.show();   // 如果窗口被最小化到任务栏，恢复显示
                mainWindow.focus();  // 将窗口置于最前并获得焦点
            }
        });

        // 调用 show() 才会真正弹出通知
        notif.show();
    }
});

// ──────────────────────────────────────────
// 5. 应用生命周期钩子
// ──────────────────────────────────────────

/**
 * app.whenReady()
 *   Electron 完成初始化后的回调。
 *   在此之前不能创建窗口、不能使用大部分 API。
 *
 *   返回 Promise，可以用 .then() 或 await。
 */
app.whenReady().then(() => {
    // Electron 准备好后，立即创建主窗口
    createWindow();

    /**
     * app.on('activate') — macOS 特有行为适配
     *
     * 在 macOS 上，关闭所有窗口后应用不会退出（与 Windows 不同），
     * 而是留在 Dock 栏。用户点击 Dock 图标时触发 'activate' 事件，
     * 此时如果没有任何窗口，需要重新创建一个。
     *
     * Windows 上这个事件通常不会被触发（因为关闭窗口 = 退出应用），
     * 但保留此逻辑不影响 Windows 行为，同时保证跨平台兼容。
     */
    app.on('activate', () => {
        // getAllWindows() 返回所有当前打开的窗口数组
        if (BrowserWindow.getAllWindows().length === 0) {
            createWindow();
        }
    });
});

/**
 * app.on('window-all-closed') — 所有窗口关闭时触发
 *
 * 在 Windows/Linux 上：关闭所有窗口 → 退出应用（调用 app.quit()）
 * 在 macOS 上：通常不退出（上面 activate 事件处理）
 * 这里不做平台判断，统一退出，简单直接。
 */
app.on('window-all-closed', () => {
    // app.quit() 会依次触发 before-quit、will-quit、quit 事件
    // 然后进程退出
    app.quit();
});

/**
 * ============================================================
 *  整体通信流程总结：
 * ============================================================
 *
 *   渲染进程 (app.js)
 *     │
 *     │  调用 window.pomodoroAPI.setAlwaysOnTop(true)
 *     │
 *     ▼
 *   preload.js (桥接层)
 *     │
 *     │  ipcRenderer.send('set-always-on-top', true)
 *     │
 *     ▼
 *   主进程 main.js (本文件)
 *     │
 *     │  ipcMain.on('set-always-on-top', ...)
 *     │  mainWindow.setAlwaysOnTop(true)
 *     │
 *     ▼
 *   操作系统 → 窗口置顶生效
 *
 *   这样设计的好处：
 *   1. 安全性 — 渲染进程被沙箱隔离，无法直接访问 Node.js/系统 API
 *   2. 可控性 — 所有系统操作都在主进程集中管理，方便调试
 *   3. 兼容性 — 只需改主进程即可适配不同平台差异
 * ============================================================
 */
