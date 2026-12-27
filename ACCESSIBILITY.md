# 无障碍说明 · Accessibility

## 我们的立场 · Our approach

研途面板希望尽可能易用，包括只用键盘、屏幕阅读器、放大、语音或其它辅助技术的使用者。无障碍是产品质量的一部分，而不是附加项。  
Mtpan aims to be usable by people using keyboards, screen readers, magnification, voice input or other assistive technology. Accessibility is part of product quality, not an add-on.

本项目**没有完成正式的无障碍审计或认证**。我们以 WCAG 2.2 AA 作为努力方向，但在没有正式评估时**不会声称已全面合规**。  
This project has **not completed a formal accessibility audit or certification**. We use WCAG 2.2 AA as an aspiration but **do not claim full conformance** without a formal evaluation.

## 目前关注与已实现的方面 · Current efforts

- 响应式布局适配桌面、平板与手机宽度；颜色、字号和间距使用统一设计变量。
- 支持 `prefers-reduced-motion`，在用户开启「减少动态效果」时降低动画干扰。
- 尽量使用原生按钮、链接和表单控件，并提供可见文字标签或 `aria-label`。
- 界面文本以中文为主，字号支持浏览器缩放。
- 本项目的 README 有中英双语；界面本身目前只有中文。 / README is bilingual; the UI is currently Chinese-only.

## 已知限制 · Known limitations

- 尚未完成键盘全流程、屏幕阅读器（NVDA / VoiceOver / TalkBack）、高对比度、200% 缩放与对比度的系统评估。
- 后台动态弹窗/表单的焦点管理、下拉刷新与 toast 提示的无障碍体验仍需逐步改进。
- 部分图标按钮或图表依赖颜色/形状表达含义，复杂数据的等价文字说明还不完整。
- 动态内容可能无法及时通知屏幕阅读器；移动端触摸目标的尺寸未逐一测量。
- 以上并非完整列表；如果你发现了新的障碍，欢迎告诉我们。

## 报告无障碍问题 · Reporting a barrier

请打开一个 [GitHub Issue](https://github.com/Rainycrew/mtpan/issues)，标题以 `[Accessibility]` 开头，并尽量说明：

- 你想完成的操作，以及发生的页面/功能。
- 实际观察到的障碍（键盘焦点、读屏播报、对比度、缩放、震动等）。
- 浏览器、操作系统和使用的辅助技术（可选）。
- **不需要提供残障信息或医疗信息**；截图/录音可选。

我们会尽力复现并记录修复方向；由于人力有限，不能保证固定处理时限。对无障碍改进的 PR 非常欢迎，请参考 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## English

Mtpan aims to be usable with keyboards, screen readers, zoom and other assistive technology. We have not completed a formal accessibility audit and do not claim WCAG conformance. Current efforts include a responsive layout, reduced-motion support, native controls and visible labels/ARIA labels where possible. Known gaps include unverified screen-reader/keyboard flows, modal focus management, color-dependent charts and incomplete text alternatives for complex data. The interface is Chinese-only at present.

To report a barrier, open a GitHub issue titled `[Accessibility]` describing the task, what happened, and your browser/OS/assistive technology if relevant. You never need to disclose disability or medical information. Accessibility PRs are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
