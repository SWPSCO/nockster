import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import {
  initSync,
  buildVault,
  importWallet,
  exportWallet,
  lockVault,
  unlockVault,
  composeUnsignedTx,
  maxSendAmount,
  verifySignedDraft,
  verifyPartialSignedDraft,
  inspectTxJam,
  validateWalletKey,
  cheetahPkhB58
} from '../packages/wallet/src/pkg/nockster_core.js';

initSync({
  module: readFileSync(new URL('../packages/wallet/src/pkg/nockster_core_bg.wasm', import.meta.url))
});
const mnemonic =
  'fluid ordinary worth width spatial program evoke defense fade unveil large dress comfort reason invest urge step fitness bleak worth pole eagle gap float';

test('vault import, lock, unlock and export preserve signing keys', () => {
  const built = buildVault('nockster test password');
  const imported = importWallet(built.vault, built.vaultKey, 'test', mnemonic);
  const before = exportWallet(imported.vault, imported.vaultKey, 'test').wallet;
  assert.equal(before.publicKey, '4Lu3cSW34WPwvDkTwKh7xB6yMZrvh3bFW7w26UDJVdboxADGkr2bTnL');
  lockVault(imported.vault, imported.vaultKey);
  assert.throws(() => exportWallet(imported.vault, imported.vaultKey, 'test'));
  assert.throws(() => unlockVault('incorrect', imported.vault));
  const unlocked = unlockVault('nockster test password', imported.vault);
  const after = exportWallet(unlocked.vault, unlocked.vaultKey, 'test').wallet;
  assert.deepEqual(after, before);
  lockVault(unlocked.vault, unlocked.vaultKey);
});

test('Max includes a private note even when the larger note covers the quoted payment', () => {
  const { source, note, recipients } = JSON.parse(
    readFileSync(new URL('./fixtures/nockster-signed.json', import.meta.url), 'utf8')
  );
  const height = 200000;
  const notes = [
    { ...note, assets: 500 * 65536 },
    { ...note, lastName: source, assets: 180_224, noteData: {} }
  ];
  const address = recipients[0].address;
  const gift = Number(maxSendAmount(source, notes, address, false, height));
  assert.equal(gift, 492.5 * 65536);
  const outputs = [{ address, gift }];
  const payment = composeUnsignedTx(source, notes, outputs, height);
  assert.equal(payment.inputNotes.length, 1);
  assert.equal(payment.feePaid, 7.5 * 65536);

  const sweep = composeUnsignedTx(source, notes, outputs, height, true);
  assert.equal(sweep.inputNotes.length, 2);
  assert.equal(sweep.feePaid, 10.25 * 65536);
  assert.equal(gift + sweep.feePaid, notes[0].assets + notes[1].assets);
  for (const delta of [-1, 1]) {
    const changed = [{ ...notes[0], assets: notes[0].assets + delta }, notes[1]];
    assert.throws(() => composeUnsignedTx(source, changed, outputs, height, true), /maximum amount changed/i);
  }
  assert.throws(
    () => composeUnsignedTx(source, notes, [...outputs, ...outputs], height, true),
    /one recipient/
  );
});

test('Nockster drafts round-trip through the Nockster firmware signing core', () => {
  const fixture = JSON.parse(
    readFileSync(new URL('./fixtures/nockster-signed.json', import.meta.url), 'utf8')
  );
  assert.equal(cheetahPkhB58(fixture.publicKey.x, fixture.publicKey.y), fixture.source);
  const draft = composeUnsignedTx(
    fixture.source,
    [fixture.note],
    fixture.recipients,
    fixture.height
  );
  assert.equal(draft.base64Tx, fixture.draft);
  assert.equal(draft.feePaid, fixture.fee);
  verifySignedDraft(draft.base64Tx, fixture.signedTx);
  const signed = inspectTxJam(fixture.signedTx);
  assert.equal(signed.spends.length, 1);
  assert.equal(signed.spends[0].isFullySigned, true);
  assert.deepEqual(signed.spends[0].signedBy, [fixture.source]);
  assert.equal(signed.feePaid, fixture.fee);
  assert.throws(() => verifySignedDraft(draft.base64Tx, draft.base64Tx));
  verifyPartialSignedDraft(draft.base64Tx, draft.base64Tx);
  verifyPartialSignedDraft(draft.base64Tx, fixture.signedTx);
  const altered = composeUnsignedTx(
    fixture.source,
    [fixture.note],
    [{ ...fixture.recipients[0], gift: fixture.recipients[0].gift + 1 }],
    fixture.height
  );
  assert.throws(() => verifySignedDraft(altered.base64Tx, fixture.signedTx));
  assert.throws(() => verifyPartialSignedDraft(draft.base64Tx, altered.base64Tx));
});

test('imports accept seed phrases and zprv and reject signing scalars', () => {
  const built = buildVault('import test password');
  const seeded = importWallet(built.vault, built.vaultKey, 'phrase', mnemonic);
  const original = exportWallet(seeded.vault, seeded.vaultKey, 'phrase').wallet;
  assert.equal(validateWalletKey(original.extendedPrivateKey), original.publicKey);
  lockVault(seeded.vault, seeded.vaultKey);
  const second = buildVault('import test password');
  const imported = importWallet(
    second.vault,
    second.vaultKey,
    'extended',
    original.extendedPrivateKey
  );
  assert.equal(
    exportWallet(imported.vault, imported.vaultKey, 'extended').wallet.publicKey,
    original.publicKey
  );
  for (const key of ['', '0'.repeat(63) + '1', '0x' + '01'.repeat(32), 'ff'.repeat(32)]) {
    assert.throws(() => validateWalletKey(key));
    assert.throws(() => importWallet(imported.vault, imported.vaultKey, 'invalid', key));
  }
  lockVault(imported.vault, imported.vaultKey);
  const unlocked = unlockVault('import test password', imported.vault);
  assert.equal(
    exportWallet(unlocked.vault, unlocked.vaultKey, 'extended').wallet.publicKey,
    original.publicKey
  );
  lockVault(unlocked.vault, unlocked.vaultKey);
});
