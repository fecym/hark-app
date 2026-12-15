<script setup lang="ts">
import { MessageCircleHeart, ShieldCheck, Sparkles } from '@lucide/vue'

defineProps<{
  title: string
  description: string
}>()
</script>

<template>
  <main class="grid min-h-dvh bg-[#FAFAFA] lg:grid-cols-[1.05fr_0.95fr]">
    <section class="relative hidden overflow-hidden bg-[#26343D] p-12 text-white lg:flex lg:flex-col">
      <div class="absolute -left-24 top-20 size-72 rounded-full bg-brand-500/20 blur-3xl" />
      <div class="absolute bottom-0 right-0 size-96 translate-x-1/3 translate-y-1/3 rounded-full bg-amber-300/10 blur-3xl" />

      <div class="relative flex items-center gap-3">
        <span class="grid size-10 place-items-center rounded-2xl bg-brand-500 shadow-lg shadow-brand-500/25">
          <MessageCircleHeart :size="21" />
        </span>
        <div>
          <div class="text-base font-semibold tracking-tight">Hark</div>
          <div class="text-[11px] text-zinc-300">慢一点，也可以</div>
        </div>
      </div>

      <div class="relative my-auto max-w-md">
        <p class="text-[11px] font-medium uppercase tracking-[0.2em] text-brand-300">
          Your quiet corner
        </p>
        <h1 class="mt-4 text-4xl font-semibold leading-[1.25] tracking-tight">
          有些话，
          <br />
          不用组织好再说。
        </h1>
        <p class="mt-5 text-sm leading-7 text-zinc-300">
          一个可以按自己的节奏说话、随时停下来、不会被催促的地方。
        </p>
      </div>

      <div class="relative grid grid-cols-2 gap-3">
        <div class="rounded-2xl border border-white/10 bg-white/5 p-4">
          <Sparkles :size="17" class="text-brand-300" />
          <p class="mt-2 text-xs font-medium">自定义语气</p>
          <p class="mt-1 text-[11px] leading-5 text-zinc-400">让每段对话更像你习惯的交流方式</p>
        </div>
        <div class="rounded-2xl border border-white/10 bg-white/5 p-4">
          <ShieldCheck :size="17" class="text-emerald-300" />
          <p class="mt-2 text-xs font-medium">私密对话</p>
          <p class="mt-1 text-[11px] leading-5 text-zinc-400">你的记录只属于你的账号</p>
        </div>
      </div>
    </section>

    <section class="flex min-h-dvh items-center justify-center px-5 py-10 sm:px-10">
      <div class="w-full max-w-[420px]">
        <div class="mb-8 flex items-center gap-2.5 lg:hidden">
          <span class="grid size-9 place-items-center rounded-xl bg-brand-600 text-white shadow-sm shadow-brand-600/20">
            <MessageCircleHeart :size="18" />
          </span>
          <div>
            <div class="text-sm font-semibold text-zinc-800">Hark</div>
            <div class="text-[11px] text-zinc-300">慢一点，也可以</div>
          </div>
        </div>

        <h2 class="text-2xl font-semibold tracking-tight text-zinc-800">{{ title }}</h2>
        <p class="mt-2 text-xs leading-6 text-zinc-500">{{ description }}</p>

        <div class="mt-8">
          <slot />
        </div>
      </div>
    </section>
  </main>
</template>
