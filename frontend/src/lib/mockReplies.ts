import type { AssistantKey, Persona } from '../types/chat'
import { truncateText } from './format'

const BASE_REPLIES: Record<AssistantKey, string[]> = {
  listen: [
    '听起来挺憋的，是那种说了也没人懂的感觉吗？',
    '换我我也会难受。你当时是怎么应对的？',
    '嗯，我听到了。这件事里最让你堵的是哪一点？',
    '这种时候先别急着想怎么办，能说出来就已经挺好了。',
  ],
  pick: [
    '先别把所有选项都端着。你现在最在意的，是省钱、省时间，还是少后悔？',
    '如果只能选一个，而且明天就要执行，我建议先选那个让你最不内耗的。',
    '把选择缩小成两个吧。其它的不是选项，是噪音。',
  ],
  night: [
    '今天就先不解决大问题了。挑一件小小的、今天还不错的瞬间，跟我说说？',
    '嗯，我在。慢慢说，不用把话组织得很完整。',
    '如果脑子还在转，就先把它放在这儿。明天再处理也来得及。',
  ],
  translate: [
    '这句话里有一层事实，还有一层你的猜测。我们可以先只看看他实际说了什么。',
    '他可能是表达方式笨，也可能真的没顾到你。这两件事需要分开判断。',
    '比起猜他的意思，更关键的是：这句话让你最不舒服的地方是什么？',
  ],
  spark: [
    '今天做一件五分钟就能完成的小事：把桌面清出一块空地，只清一块。',
    '去楼下走一圈，但别带任务。只看三样你平时没注意的东西。',
    '给自己倒杯水，然后挑一首很久没听的歌。就做这两件。',
  ],
}

const TONE_REPLIES: Record<string, (base: string, persona: Persona) => string> = {
  twGirl: (base, persona) =>
    `齁～${base.replace(/。$/, '')}喔，${persona.userName}慢慢说，我在的啦。`,
  savage: (base, persona) =>
    `啧，这事儿确实挺让人无语的。${base.replace(/。$/, '')}，${persona.userName}，你说是不是？`,
  scholar: (base, persona) =>
    `此事听来，最难堪处未必在事情本身，而在心中那一层回响。${base.replace(/。$/, '')}，${persona.userName}以为如何？`,
  anime: (base, persona) =>
    `诶诶，我听到啦！${base.replace(/。$/, '')}～${persona.userName}先深呼吸一下！(๑•̀ㅂ•́)و✧`,
  dongbei: (base, persona) =>
    `哎哟，这事儿搁谁身上都得憋屈一下。${base.replace(/。$/, '')}，老铁，${persona.userName}你说是不是这么个理儿？`,
}

export function generateMockReply(
  assistantKey: AssistantKey,
  persona: Persona,
  userText: string,
): string {
  const pool = BASE_REPLIES[assistantKey]
  const base = pool[Math.floor(Math.random() * pool.length)]
  const lower = userText.toLowerCase()

  let reply: string
  if (lower.includes('你好') || lower.includes('在吗')) {
    reply = `在呢，${persona.userName}。今天想聊点什么？`
  } else if (/难受|委屈|生气|烦|累|焦虑/.test(userText)) {
    reply = base
  } else if (/怎么办|选哪个|要不要/.test(userText)) {
    reply = BASE_REPLIES.pick[0]
  } else {
    reply = `${base}`
  }

  const toneReply = TONE_REPLIES[persona.toneKey]
  if (toneReply) reply = toneReply(reply, persona)

  const limit = Math.max(20, persona.maxReplyLen)
  if (Array.from(reply).length > limit) {
    reply = `${truncateText(reply, Math.max(1, limit - 1))}…`
  }

  return reply
}
