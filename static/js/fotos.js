    // Elementos da janela de fotografia ampliada
    const lightbox = document.getElementById('foto-lightbox');
    const lightboxImagem = document.querySelector('.foto-lightbox-imagem');
    const botaoFechar = document.querySelector('.foto-lightbox-fechar');

    // Guarda o botão da fotografia para devolver o foco ao fechar
    let botaoFotografiaAnterior = null;

    // Abre a fotografia selecionada
    function abrirFotografia(botao) {
        const caminhoImagem = botao.dataset.lightboxSrc;
        const descricaoImagem = botao.dataset.lightboxAlt;

        if (!caminhoImagem) {
            return;
        }

        botaoFotografiaAnterior = botao;

        lightboxImagem.src = caminhoImagem;
        lightboxImagem.alt = descricaoImagem || 'Fotografia ampliada';

        lightbox.hidden = false;
        lightbox.setAttribute('aria-hidden', 'false');

        // Impede que a página role enquanto a janela estiver aberta
        document.body.style.overflow = 'hidden';

        // Deixa o botão de fechar pronto para uso
        botaoFechar.focus();
    }

    // Fecha a janela e limpa a imagem carregada
    function fecharFotografia() {
        lightbox.hidden = true;
        lightbox.setAttribute('aria-hidden', 'true');

        lightboxImagem.src = '';
        lightboxImagem.alt = '';

        document.body.style.overflow = '';

        // Devolve o foco à fotografia que foi selecionada
        if (botaoFotografiaAnterior) {
            botaoFotografiaAnterior.focus();
            botaoFotografiaAnterior = null;
        }
    }

    // Adiciona o evento de clique a todas as fotografias
    document.querySelectorAll('[data-lightbox-src]').forEach(function (botao) {
        botao.addEventListener('click', function () {
            abrirFotografia(botao);
        });
    });

    // Fecha ao clicar no botão X
    botaoFechar.addEventListener('click', fecharFotografia);

    // Fecha ao clicar no fundo escuro, mas não na imagem
    lightbox.addEventListener('click', function (evento) {
        if (evento.target === lightbox) {
            fecharFotografia();
        }
    });

    // Fecha ao pressionar a tecla Esc
    document.addEventListener('keydown', function (evento) {
        if (evento.key === 'Escape' && !lightbox.hidden) {
            fecharFotografia();
        }
    });