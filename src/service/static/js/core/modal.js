window.showModal = function ({ title = '', body = '', confirmText = '确定', cancelText = '取消', onConfirm = null, danger = false }) {
  const mask = document.createElement('div');
  mask.className = 'modal-mask';
  mask.id = 'modalMask';
  mask.innerHTML = `
    <div class="modal">
      <div class="modal-header">${esc(title)}</div>
      <div class="modal-body">${body}</div>
      <div class="modal-footer">
        <button class="btn btn-outline" onclick="closeModal()">${esc(cancelText)}</button>
        <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" id="modalConfirm">${esc(confirmText)}</button>
      </div>
    </div>`;
  document.body.appendChild(mask);
  document.getElementById('modalConfirm').onclick = async () => {
    if (!onConfirm) return closeModal();
    try {
      await onConfirm(mask);
      closeModal();
    } catch (e) {
      showToast(e.message || '操作失败', 'error');
    }
  };
  mask.addEventListener('click', e => { if (e.target === mask) closeModal(); });
};

window.closeModal = function () {
  const mask = document.getElementById('modalMask');
  if (mask) mask.remove();
};
