<script lang="ts">
  import { onMount } from 'svelte';
  import { formatExactNocks } from '../../utils/nicks';

  export let address: string;
  export let amount: bigint;
  export let fee: bigint;
  export let onCancel: () => void;
  export let onContinue: () => void;

  let dialog: HTMLDialogElement;
  onMount(() => {
    dialog.showModal();
    return () => dialog.close();
  });
</script>

<dialog bind:this={dialog} aria-labelledby="sweep-title" oncancel={onCancel}>
  <h2 id="sweep-title">Spend your full available balance?</h2>
  <p>Send <strong>{formatExactNocks(amount)} NOCK</strong> to</p>
  <code>{address}</code>
  <p>Network fee &nbsp; {formatExactNocks(fee)} NOCK</p>
  <strong>Total &nbsp; {formatExactNocks(amount + fee)} NOCK</strong>
  <p>If you meant to send a smaller amount, cancel and edit it.</p>
  <button type="button" onclick={onCancel}>Cancel</button>
  <button type="button" class="continue" onclick={onContinue}>Review full balance</button>
</dialog>

<style>
  dialog {
    width: min(320px, calc(100vw - 40px));
    box-sizing: border-box;
    border: 1px solid var(--color-border, #ddd);
    border-radius: 16px;
    padding: 24px;
    color: var(--color-text, #111);
    background: var(--color-background, white);
    overflow-wrap: anywhere;
  }
  dialog::backdrop {
    background: #0008;
  }
  h2 {
    margin: 0;
    font-size: 20px;
  }
  button {
    width: 100%;
    padding: 12px;
    border: 0;
    border-radius: 8px;
    font: inherit;
    cursor: pointer;
  }
  .continue {
    margin-top: 10px;
    background: #b42318;
    color: white;
  }
</style>
