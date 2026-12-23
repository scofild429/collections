---
title: "I-B-08 PPO 强化学习微调"
unlisted: true
permalink: ai/llm_training/llm_rl_fine_tuning_with_ppo_zh
---

[[llm-rl-fine-tuning-with-ppo_en|I-B-08 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

**强化学习**（reinforcement learning，RL）靠尝试和奖励来教：试一下，拿一个分数，多做拿高分的事。它可以用来改进语言模型。模型写出的每个 token 算一个 **动作**（action），写完的回答得到一个分数（**奖励**，reward）。

这一篇先建立这种看问题的方式，然后依次讲：怎样估计哪些 token 起了作用（优势和 GAE）；预测分数的 critic 从什么中学习；方法怎样从基本的策略梯度经过 TRPO 发展到 **PPO**（Proximal Policy Optimization，近端策略优化）；完整的一轮 PPO 怎样进行；最后给出 PPO 损失的 PyTorch 代码。一般的强化学习背景见 [[rl-policy-gradient-and-actor-critic_zh|I-A-04 策略梯度与 Actor-Critic]]；[[llm-grpo_zh|I-B-09 GRPO]] 去掉了 critic，[[llm-dpo_zh|I-B-10 DPO]] 则不用强化学习，直接从偏好对中学习。

## 1. 把 token 当作动作

对于 prompt $x$ 和回答 token $y_0,\ldots,y_{T-1}$，**状态** $s_t=(x,y_{<t})$ 是 prompt 加上到目前为止的回答，**动作** $a_t=y_t$ 是下一个 token，下一个状态就是在后面添上这个 token。回答可以用一个特殊的结束 token（EOS）结尾。如果你在一个长度上限处把回答切断，就得明确决定：这算真正的结束，还是一次截断。

模型，也就是 **策略**（policy），是 $\pi_\theta$，$\theta$ 代表它的权重。假设起始 prompt 以及状态如何随动作变化，都和 $\theta$ 无关。那么一次完整的运行（一条 **轨迹**，trajectory）$\tau=(s_0,a_0,\ldots,s_{T-1},a_{T-1},s_T)$ 的概率是

$$
P_\theta(\tau)=\rho_0(s_0)\prod_{t=0}^{T-1}\pi_\theta(a_t\mid s_t)p(s_{t+1}\mid s_t,a_t),
$$

并且

$$
J(\theta)=\mathbb E_{\tau\sim\pi_\theta}[R(\tau)],\qquad
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t).
$$

$J(\theta)$ 是平均奖励，也就是要尽量增大的那个量。这里 $T$ 是这条轨迹里的动作个数，不是可选动作的个数。

取对数再求梯度时，和 $\theta$ 无关的项都消失了，所以只剩下策略自己的概率。因此只要奖励本身和 $\theta$ 无关，就有 $\nabla_\theta\mathbb E[R(\tau)]=\mathbb E[R(\tau)\nabla_\theta\log P_\theta(\tau)]$；每一步的推导见 [[rl-policy-gradient-and-actor-critic_zh#3.1 从目标函数到估计量|I-A-04 推导]]。

如果奖励中有一部分直接依赖 $\theta$，它的导数得单独处理。对语言模型的回答来说，回答总会结束，所以折扣 $\gamma=1$（不打折扣）很常见，但不是规定。

## 2. 优势估计与 GAE

**优势**（advantage）回答的是“从这里看，这个 token 比平常更好还是更差？”。价值 $V$、动作价值 $Q$ 和优势 $A=Q-V$ 的定义见 [[rl-mdp-and-bellman-equations_zh#3. 价值函数与优势|I-A-01 价值函数与优势]]。下文中 $r_{t+1}$ 是动作 $a_t$ 之后来的奖励；有些书把同一个奖励写作 $r_t$。

一种估计方法是：把 $n$ 步里实际拿到的奖励加起来，之后的部分全用 critic 的估计 $V$。回答结束后取 $V=0$，$n$ 步估计就是

$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k r_{t+k+1}+\gamma^nV_{\rm old}(s_{t+n})-V_{\rm old}(s_t)
=\sum_{k=0}^{n-1}\gamma^k\delta_{t+k},
$$

其中 $\delta_t=r_{t+1}+\gamma V_{\rm old}(s_{t+1})-V_{\rm old}(s_t)$ 是一步的“意外”：实际发生的减去预期的。这个估计沿途加起来的是真实的 **奖励**，只在最后用一次估计（**自举**，bootstrapping）。中间的各步并不是一串价值估计之和。$n$ 短，估计稳定，但可能有偏差；$n$ 长，估计没有偏差，但噪声大。**广义优势估计**（generalized advantage estimation，GAE）把所有的 $n$ 混合起来，权重每一步按 $\lambda$ 缩小。对于一次长度为 $T$ 的运行（rollout）：

$$
\hat A_t^{\rm GAE}=\sum_{l=0}^{T-t-1}(\gamma\lambda)^l\delta_{t+l},
\qquad \hat G_t=\hat A_t^{\rm GAE}+V_{\rm old}(s_t).
$$

回答真正结束时，最后的价值取零；只是被切断时，用 critic 的估计。无穷多个 $n$ 步估计混合时，权重是 $(1-\lambda)\lambda^{n-1}$。对于会结束的运行，剩下的权重必须全部给最后一个估计；不能直接把级数截掉。GAE 不需要训练出来的奖励模型：奖励也可以来自固定规则或自动检查程序。参见 [GAE](https://arxiv.org/html/1506.02438v6)。

## 3. Critic 的目标

**critic** 预测 **回报**（return），也就是之后还会拿到的总奖励。它的学习方式，是让自己的预测更接近第 2 节的目标 $\hat G_t$，这个目标保持固定：

$$
L_V(\psi)=\mathbb E_t[(V_\psi(s_t)-\operatorname{stopgrad}(\hat G_t))^2].
$$

在这次更新中，目标必须保持固定（“stopgrad” 的意思是训练不会改变它）。如果你不固定它，写成 $(V_\psi-(\hat A+V_\psi))^2$，同一个可训练的 $V_\psi$ 就出现在两边，预测被抵消了，梯度就是错的。

## 4. 从 VPG 到 TRPO 再到 PPO

### 4.1 普通策略梯度（VPG）

基本方法按每个 token 的优势成比例地提高它的概率。对于会结束、不打折扣的回合，梯度的估计是

$$
\hat g=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t)\hat A_t.
$$

VPG 让这个按固定优势加权的对数概率之和尽量大。打折扣时，公式前面还要多乘一个 $\gamma^t$ 因子（[[rl-policy-gradient-and-actor-critic_zh#3. REINFORCE 与对数导数技巧|I-A-04 REINFORCE]]）。减去一个只取决于状态的 **基线**（baseline），能让估计的噪声更小，而平均来说并不会让它出错。不过优势本身也是估计出来的，可能会让结果略有偏差。更新策略（**actor**）时，优势保持固定。每一步迈多大、估计的噪声有多大，决定了训练能不能保持稳定。

### 4.2 TRPO

VPG 的问题是，一大步就可能把策略毁掉。**TRPO** 限制每次更新能挪多远。数据是由旧策略 $\pi_{\rm old}$ 产生的。**比率** $\rho_t(\theta)=\pi_\theta(a_t\mid s_t)/\pi_{\rm old}(a_t\mid s_t)$ 说明新策略把每个 token 的概率变大或变小了多少。TRPO 用这些比率构造一个 **替代目标**（surrogate），让它尽量大，同时让平均 KL 散度（衡量两个策略有多不一样）保持在一个上限 $\delta$ 以下：

$$
\max_\theta\;\mathbb E_{t\sim\pi_{\rm old}}[\rho_t(\theta)\hat A_t],
\qquad\text{subject to }\mathbb E_t[D_{KL}(\pi_{\rm old}(\cdot\mid s_t)\|\pi_\theta(\cdot\mid s_t))]\le\delta.
$$

它用的是旧策略走过的状态，而且优化只是近似的。比率修正了选哪些 token，但没有精确修正你最终会走到哪些状态。所以平均 KL 的上限并不能保证每次更新都让情况变好。真实的 TRPO 只是对理论的近似；光有比率，也不能保证旧数据可以随意重复使用。参见 [TRPO](https://arxiv.org/abs/1502.05477)。

### 4.3 PPO

PPO 用更简单的办法得到类似的效果。它不设硬性上限，而是把比率 **裁剪**（clip）掉，这样把比率推过 $1\pm\epsilon$ 就得不到任何好处：

$$
L^{\rm CLIP}=\mathbb E_t[\min(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t)].
$$

**actor** 最小化 $\mathcal L_{actor}=-L^{\rm CLIP}$。完整的损失再加上第 3 节的 critic 损失（乘一个权重），还可以再加一个鼓励保留随机性的 **熵** 奖励（entropy，从损失里减掉）。裁剪只是去掉了继续往前推的 *动力*。它 **不是** 对每个比率或 KL 散度的硬性上限，也不保证稳定地变好。$\epsilon$ 是一个要你调的设置（**超参数**，hyperparameter）。PPO 用得很广，但它不是对齐语言模型的唯一标准方法。参见 [PPO](https://arxiv.org/abs/1707.06347)。

## 5. 一轮 PPO 采样与更新

一轮里有好几个容易搞混的模型和概念。要把它们分清楚：

| 组成部分 | 作用 |
|---|---|
| 当前 actor | 正在训练的策略 |
| 旧策略 | 写出这批回答（这次 **采样**，rollout）的策略。把它给每个 token 的对数概率存下来 |
| 参考策略 | 通常是一个冻结的锚点，让模型不要离它太远。它和旧策略不是一回事 |
| 奖励来源 | 训练出来的奖励模型、自动检查程序，或者按规则打的分 |
| Critic | 预测从每个前缀起之后还会拿到的（塑形后的）总奖励，而不只是下一个 token 的奖励 |

奖励通常会加上一个偏离参考策略的惩罚来重新塑形。设 $\ell_t^{\rm old}$ 和 $\ell_t^{\rm ref}$ 分别是被选中的 token 在旧策略和参考策略下的对数概率，采样时一种常见的做法是

$$
\tilde r_{t+1}=r_{t+1}-\beta(\ell_t^{\rm old}-\ell_t^{\rm ref}).
$$

对单个 token 来说，这个对数比率可能是负的。在旧策略的选择上取平均，它就等于这个状态下的 KL 散度 $D_{KL}(\pi_{\rm old}\|\pi_{\rm ref})$。给整个回答的那一个分数，加在回答最后一个真实的 token 上，而不是每个 token 上。

```mermaid
flowchart TD
    Prompt["Prompt"] --> Rollout["旧策略采样回答"]
    Rollout --> Stored["保存 token 和旧动作的对数概率"]
    Rollout --> Reward["奖励评分"]
    Rollout --> Reference["参考策略的动作对数概率"]
    Rollout --> Critic["旧的价值估计"]
    Stored --> Shaped["塑形后的逐 token 奖励"]
    Reward --> Shaped
    Reference --> Shaped
    Shaped --> GAE["GAE 和固定的回报目标"]
    Critic --> GAE
    GAE --> Update["小批量更新 actor 和 critic"]
    Stored --> Update
    Update --> Rollout
```

工作顺序如下。生成回答时不记录梯度。把优势和回报目标算一次并存起来。然后对每个更新用的小批次（**小批量**，minibatch），重新计算当前策略的对数概率和价值。PPO 会把这批数据过好几遍（好几个 **epoch**），旧的对数概率在所有轮次里都保持不变。每次更新前清空梯度。确保参考策略的对数概率、优势和目标都保持固定（断开梯度）。

## 6. PyTorch 损失函数工具

这些函数负责数值计算的部分，**不是一个完整的训练程序**。它们假设：没有无穷大或缺失的数，每行一个回答，回答在右端填充，每个回答至少有一个真实的 token（用一个 **掩码**，mask，标出来）。`bootstrap` 在回答真正结束的地方为零，在被切断的地方可以不为零。模型的因果掩码必须保证，没有任何价值或分数能偷看回答后面的 token。

```python
import torch
import torch.nn.functional as F


def action_log_probs(logits, token_ids):
    # 完整的 prompt+response：位置 j 的 logits 预测第 j+1 个 token。
    # 输出：[batch, sequence_length - 1]，尚未按回答掩码筛选。
    return F.log_softmax(logits[:, :-1].float(), dim=-1).gather(
        -1, token_ids[:, 1:].unsqueeze(-1)
    ).squeeze(-1)


@torch.no_grad()
def gae_returns(rewards, old_values, mask, bootstrap, gamma=1.0, lam=0.95):
    # rewards/old_values/mask：[B, T]，只包含回答部分的位置。
    mask = mask.bool()
    if not mask.any(dim=1).all():
        raise ValueError("Each response must contain at least one valid token")
    if (mask[:, 1:] & ~mask[:, :-1]).any():
        raise ValueError("Expected right padding with no gaps")
    advantages = torch.zeros_like(rewards)
    running = torch.zeros_like(bootstrap)
    next_value = bootstrap.clone()
    for t in range(rewards.shape[1] - 1, -1, -1):
        valid = mask[:, t]
        delta = rewards[:, t] + gamma * next_value - old_values[:, t]
        candidate = delta + gamma * lam * running
        running = torch.where(valid, candidate, running)
        advantages[:, t] = torch.where(valid, running, 0.0)
        next_value = torch.where(valid, old_values[:, t], next_value)
    returns = torch.where(mask, advantages + old_values, 0.0)
    return advantages, returns


def ppo_loss(new_logps, old_logps, advantages, new_values, returns,
             mask, clip_eps=0.2, value_weight=0.5):
    # 所有输入均为 [B, T]，与采样得到的回答动作对齐。
    mask = mask.bool()
    if not mask.any():
        raise ValueError("No valid response tokens")
    # 先筛选再求指数：填充位置的 logp 不进入损失。
    ratio = (new_logps[mask] - old_logps.detach()[mask]).exp()
    adv = advantages.detach()[mask]
    actor = -torch.minimum(
        ratio * adv, ratio.clamp(1 - clip_eps, 1 + clip_eps) * adv
    ).mean()
    critic = (new_values[mask] - returns.detach()[mask]).square().mean()
    return actor + value_weight * critic, actor, critic
```

回答掩码要和 **右移一位** 的目标对齐，因为位置 $j$ 的分数预测的是 token $j+1$。单独的 `log_softmax` 形状仍是 `[B,L,V]`，词表里每个词都有一个概率。`gather` 挑出实际被选中的那个 token，并去掉词表这个维度。如果 EOS 是回答的一部分，就把它算作真实的 token。这个例子把整个批次里所有真实的 token 放在一起平均，所以越长的回答分量越重。先在每个回答内部平均，是另一种同样可行的选择。

2026-12-11 用 PyTorch 2.15.0（CPU）在一个右端填充的小批次上检查过：`gae_returns` 与手算的 GAE 一致，`action_log_probs` 返回形状 `[batch, sequence_length - 1]`，`ppo_loss` 能在对齐好的张量上运行。
