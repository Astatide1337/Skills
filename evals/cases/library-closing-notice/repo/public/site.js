const dialog = document.querySelector('.ask-dialog')
document.querySelector('.ask').addEventListener('click', () => dialog.showModal())
dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close())
