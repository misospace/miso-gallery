# Changelog

## [0.5.0](https://github.com/misospace/miso-gallery/compare/0.4.0...0.5.0) (2027-01-01)


### Features

* **deps:** update dependency coverage (7.17.5 → 7.18.0) ([#716](https://github.com/misospace/miso-gallery/issues/716)) ([a415411](https://github.com/misospace/miso-gallery/commit/a41541194870b6e398629c896d3df4e7ee2a3db9))
* **deps:** update dependency cryptography (50.0.2 → 51.0.0) ([#720](https://github.com/misospace/miso-gallery/issues/720)) ([358671a](https://github.com/misospace/miso-gallery/commit/358671ac0552502c2a2cd6545acd00c582dd4008))
* **deps:** update dependency gunicorn (26.2.0 → 27.0.0) ([#667](https://github.com/misospace/miso-gallery/issues/667)) ([d6ad2ad](https://github.com/misospace/miso-gallery/commit/d6ad2add363e61f94b9dfddf1fd4408237a137cf))
* **deps:** update dependency idna (3.20 → 3.21) ([#732](https://github.com/misospace/miso-gallery/issues/732)) ([1754491](https://github.com/misospace/miso-gallery/commit/175449119a717585ae8743c3aa2b0cfd936a57a7))
* **deps:** update dependency idna (3.21 → 3.22) ([#752](https://github.com/misospace/miso-gallery/issues/752)) ([e0c5b54](https://github.com/misospace/miso-gallery/commit/e0c5b547a843c55dd1e89c06ccab70c6fcc4f591))
* **deps:** update dependency packaging (26.3 → 26.4) ([#705](https://github.com/misospace/miso-gallery/issues/705)) ([bd1b40a](https://github.com/misospace/miso-gallery/commit/bd1b40a090cb6943be61179985097ed8d40043d6))
* **deps:** update dependency pycparser (3.12 → 3.13) ([#810](https://github.com/misospace/miso-gallery/issues/810)) ([6c2c8a8](https://github.com/misospace/miso-gallery/commit/6c2c8a8ec796137a114954747baa41b9001e5f9f))
* **deps:** update python dependencies ([#697](https://github.com/misospace/miso-gallery/issues/697)) ([4073e05](https://github.com/misospace/miso-gallery/commit/4073e05964eb3af75f0c5fc61594240907486341))
* **deps:** update python dependencies ([#704](https://github.com/misospace/miso-gallery/issues/704)) ([8d40ac1](https://github.com/misospace/miso-gallery/commit/8d40ac1835d6a98ba84d4aad18cc876b99e53177))
* **deps:** update python dependencies ([#783](https://github.com/misospace/miso-gallery/issues/783)) ([82f54bb](https://github.com/misospace/miso-gallery/commit/82f54bb9a6317fdbac2196df1a945442d681c59e))
* **ui:** add shared light, dark and system theme controller ([#801](https://github.com/misospace/miso-gallery/issues/801)) ([#805](https://github.com/misospace/miso-gallery/issues/805)) ([d62979b](https://github.com/misospace/miso-gallery/commit/d62979b5bbd2efbfea6d13672ebb90491ff905d2))


### Bug Fixes

* **audit:** emit trash_purge security event from /trash/purge (issue [#670](https://github.com/misospace/miso-gallery/issues/670)) ([#673](https://github.com/misospace/miso-gallery/issues/673)) ([ba38ea0](https://github.com/misospace/miso-gallery/commit/ba38ea04375b5ff1b8954a7eeb19faa30cd06f41))
* **auth:** compare API keys as UTF-8 bytes (issue [#653](https://github.com/misospace/miso-gallery/issues/653)) ([#657](https://github.com/misospace/miso-gallery/issues/657)) ([c2de10c](https://github.com/misospace/miso-gallery/commit/c2de10c2fe669cc38bb2971f833fa0ad9ea08098))
* **auth:** compare plaintext password as UTF-8 bytes (issue [#648](https://github.com/misospace/miso-gallery/issues/648)) ([#652](https://github.com/misospace/miso-gallery/issues/652)) ([6c259c9](https://github.com/misospace/miso-gallery/commit/6c259c9c66ec57aca159ea5a3208ec6851cb6cdd))
* **ci:** isolate main image build concurrency from pull requests (issue [#726](https://github.com/misospace/miso-gallery/issues/726)) ([#737](https://github.com/misospace/miso-gallery/issues/737)) ([e7bad4d](https://github.com/misospace/miso-gallery/commit/e7bad4d75e8553ca87acbbb06f052b59095334de))
* **config:** fall back on malformed numeric env vars instead of crashing import ([#796](https://github.com/misospace/miso-gallery/issues/796)) ([#797](https://github.com/misospace/miso-gallery/issues/797)) ([30aa574](https://github.com/misospace/miso-gallery/commit/30aa574b74eac64623f2bc2a94999ee2d90d2122))
* **deps:** update dependency authlib (1.9.10 → 1.9.11) ([#724](https://github.com/misospace/miso-gallery/issues/724)) ([9a4fcc3](https://github.com/misospace/miso-gallery/commit/9a4fcc3d3e3dcbe605866749657fbc94de2967c1))
* **deps:** update dependency authlib (1.9.11 → 1.9.12) ([#768](https://github.com/misospace/miso-gallery/issues/768)) ([ab65680](https://github.com/misospace/miso-gallery/commit/ab65680fff7d3400c76147105e28fc895d76e6b5))
* **deps:** update dependency authlib (1.9.5 → 1.9.6) ([#679](https://github.com/misospace/miso-gallery/issues/679)) ([0e46ed5](https://github.com/misospace/miso-gallery/commit/0e46ed5e4f38e50e55e46fb78642be0b8d89950a))
* **deps:** update dependency authlib (1.9.6 → 1.9.8) ([#683](https://github.com/misospace/miso-gallery/issues/683)) ([df35ea9](https://github.com/misospace/miso-gallery/commit/df35ea9058b6b9b7fc9dcc7dc68e4fe8aac016a7))
* **deps:** update dependency authlib (1.9.8 → 1.9.9) ([#684](https://github.com/misospace/miso-gallery/issues/684)) ([96b0566](https://github.com/misospace/miso-gallery/commit/96b0566ff5556631afbcf566899faae61111d968))
* **deps:** update dependency charset-normalizer (3.5.2 → 3.5.3) ([#702](https://github.com/misospace/miso-gallery/issues/702)) ([1bdb2ff](https://github.com/misospace/miso-gallery/commit/1bdb2ff809256a42508cf5e1e4596ca0913080fd))
* **deps:** update dependency click (8.5.0 → 8.5.1) ([#646](https://github.com/misospace/miso-gallery/issues/646)) ([c683c15](https://github.com/misospace/miso-gallery/commit/c683c151e2f17857d49a902cd4eb084fe83accf3))
* **deps:** update dependency coverage (7.18.0 → 7.18.1) ([#794](https://github.com/misospace/miso-gallery/issues/794)) ([4896ba5](https://github.com/misospace/miso-gallery/commit/4896ba55432fa0264d1ef96f5fd9e33756d40a5a))
* **deps:** update dependency cryptography (51.0.0 → 51.0.1) ([#733](https://github.com/misospace/miso-gallery/issues/733)) ([b26ade1](https://github.com/misospace/miso-gallery/commit/b26ade10b2fac07acc38b1aa85218455f9594c4b))
* **deps:** update dependency gunicorn (27.0.0 → 27.0.1) ([#678](https://github.com/misospace/miso-gallery/issues/678)) ([eb69e26](https://github.com/misospace/miso-gallery/commit/eb69e26bc8816f852423b8b11cb5ef530598ac9b))
* **deps:** update dependency pip (26.3 → 26.3.1) ([#744](https://github.com/misospace/miso-gallery/issues/744)) ([6b02e07](https://github.com/misospace/miso-gallery/commit/6b02e072439a212f177401025b68f42eaf36b38c))
* **deps:** update dependency python (3.15.2 → 3.15.3) ([#740](https://github.com/misospace/miso-gallery/issues/740)) ([2786c85](https://github.com/misospace/miso-gallery/commit/2786c8514f54a3705eae408fb9ec812716676263))
* **deps:** update dependency redis (8.2.0 → 8.2.1) ([#764](https://github.com/misospace/miso-gallery/issues/764)) ([92834ae](https://github.com/misospace/miso-gallery/commit/92834aea6b13c636ee9e23aa0ef6937f8f6e76bd))
* **deps:** update dependency ruff (0.17.5 → 0.17.6) ([#695](https://github.com/misospace/miso-gallery/issues/695)) ([15917f8](https://github.com/misospace/miso-gallery/commit/15917f81e90a7e3394ed51278a53fd637d604a90))
* **deps:** update dependency ruff (0.17.6 → 0.17.7) ([#748](https://github.com/misospace/miso-gallery/issues/748)) ([20404a4](https://github.com/misospace/miso-gallery/commit/20404a4116c0be43c8770ef59317dc7c818ba998))
* **deps:** update dependency ruff (0.17.7 → 0.17.8) ([#769](https://github.com/misospace/miso-gallery/issues/769)) ([89f2f7e](https://github.com/misospace/miso-gallery/commit/89f2f7e4a7e98c7f6fcecde9ab90937f7b3dbd21))
* **deps:** update dependency urllib3 (2.8.0 → 2.8.1) ([#766](https://github.com/misospace/miso-gallery/issues/766)) ([7c6b849](https://github.com/misospace/miso-gallery/commit/7c6b84985e3c4a72dd5d7733f6b2177f51789420))
* **deps:** update python dependencies ([#676](https://github.com/misospace/miso-gallery/issues/676)) ([e48959a](https://github.com/misospace/miso-gallery/commit/e48959a68f04a8544d06eca6fed8060e149e28dd))
* **docker:** add HEALTHCHECK backed by the read-only /health endpoint ([#789](https://github.com/misospace/miso-gallery/issues/789)) ([#791](https://github.com/misospace/miso-gallery/issues/791)) ([1e00ae1](https://github.com/misospace/miso-gallery/commit/1e00ae1c9b5e3fc61269c72dc1a505c9993638c9))
* **favicon:** serve a small bundled default icon (issue [#773](https://github.com/misospace/miso-gallery/issues/773)) ([#780](https://github.com/misospace/miso-gallery/issues/780)) ([3cc1c69](https://github.com/misospace/miso-gallery/commit/3cc1c69bb1fd3739202bb85f136840a82d803aee))
* **frontend:** bind index delete/tag handlers via listeners under the nonce-only CSP (issue [#701](https://github.com/misospace/miso-gallery/issues/701)) ([#714](https://github.com/misospace/miso-gallery/issues/714)) ([635cd9f](https://github.com/misospace/miso-gallery/commit/635cd9f56e4c6503434be2363db9541cb08eb9bd))
* **frontend:** bind the Empty Trash confirm to a submit listener (issue [#715](https://github.com/misospace/miso-gallery/issues/715)) ([#734](https://github.com/misospace/miso-gallery/issues/734)) ([0ef4138](https://github.com/misospace/miso-gallery/commit/0ef413844536f5f50b02b856c9c30cb62df42e5c))
* **frontend:** bind the Purge Old Trash confirm to a submit listener (issue [#735](https://github.com/misospace/miso-gallery/issues/735)) ([#738](https://github.com/misospace/miso-gallery/issues/738)) ([a8a7e18](https://github.com/misospace/miso-gallery/commit/a8a7e1833a8c543478f2fbf8fe7c3d75d3e8329c))
* **frontend:** exclude filtered-out cards from bulk selection (issue [#741](https://github.com/misospace/miso-gallery/issues/741)) ([#745](https://github.com/misospace/miso-gallery/issues/745)) ([d974ae9](https://github.com/misospace/miso-gallery/commit/d974ae961e0bc9dbef8c7dc2936942cd706a6868))
* **gallery:** apply root category search before the listing cap ([#761](https://github.com/misospace/miso-gallery/issues/761)) ([ca9adb5](https://github.com/misospace/miso-gallery/commit/ca9adb502280b86d9ad86d3b325d7fa16c04c8f3))
* **gallery:** base LLM has_more on real scan truncation (issue [#708](https://github.com/misospace/miso-gallery/issues/708)) ([#728](https://github.com/misospace/miso-gallery/issues/728)) ([3ad74ba](https://github.com/misospace/miso-gallery/commit/3ad74ba1d2c3cae2f4e092d912b073285549cd1a))
* **gallery:** flag /recent truncation only on eligible media beyond scan limit ([#690](https://github.com/misospace/miso-gallery/issues/690)) ([7eed180](https://github.com/misospace/miso-gallery/commit/7eed1803ddac43b5c68ef1ae56e2a9d9e7414675))
* **gallery:** guard is_symlink precedents so vanished files drop instead of 500 (issue [#700](https://github.com/misospace/miso-gallery/issues/700)) ([#718](https://github.com/misospace/miso-gallery/issues/718)) ([3c2d63a](https://github.com/misospace/miso-gallery/commit/3c2d63a9d29f3a1321f3da741f00c0800797e391))
* **gallery:** hide the scan limit banner when the listing ends exactly at the cap ([#763](https://github.com/misospace/miso-gallery/issues/763)) ([c6ad6ee](https://github.com/misospace/miso-gallery/commit/c6ad6ee4e8dfdcb4717798b14a8c935b23fd33fe))
* **gallery:** honor suffix byte ranges (bytes=-N) in video range serving ([#727](https://github.com/misospace/miso-gallery/issues/727)) ([455a2fb](https://github.com/misospace/miso-gallery/commit/455a2fb6f164f9a82e693dcec416199f322e975e))
* **gallery:** rate limit /view/ and /images/ full-size media like /thumb/ (issue [#706](https://github.com/misospace/miso-gallery/issues/706)) ([#721](https://github.com/misospace/miso-gallery/issues/721)) ([441336d](https://github.com/misospace/miso-gallery/commit/441336d59ae2aadbae24b6b2d3edca2fac15d141))
* **gallery:** render GIF previews as images in the main gallery ([#760](https://github.com/misospace/miso-gallery/issues/760)) ([8351b09](https://github.com/misospace/miso-gallery/commit/8351b09bf72d3435e6c3b0dd2156dca5a8184bdb)), refs [#759](https://github.com/misospace/miso-gallery/issues/759)
* **gallery:** URL-encode folder names in header breadcrumb links ([#753](https://github.com/misospace/miso-gallery/issues/753)) ([a95ab32](https://github.com/misospace/miso-gallery/commit/a95ab32077a7ce1af7a12320dc0b5043861f84f3))
* **gallery:** use image-only candidates for automatic folder covers ([#746](https://github.com/misospace/miso-gallery/issues/746)) ([69562b1](https://github.com/misospace/miso-gallery/commit/69562b1e540e2b89f5a04e8626aa2027138a7be8))
* **health:** clean up write-probe tempfile in finally block (issue [#651](https://github.com/misospace/miso-gallery/issues/651)) ([#659](https://github.com/misospace/miso-gallery/issues/659)) ([f0c58fe](https://github.com/misospace/miso-gallery/commit/f0c58fea9b4809a54e74271f3677fe00ec8f8e66))
* **llm-api:** terminate enumeration paging above the cap (issue [#729](https://github.com/misospace/miso-gallery/issues/729)) ([#767](https://github.com/misospace/miso-gallery/issues/767)) ([41f2cc0](https://github.com/misospace/miso-gallery/commit/41f2cc0046c0cd49ba7022471a330236472d0b26))
* **media:** guard post-existence stat() races on index, /thumb, dedup, and trash paths (issue [#668](https://github.com/misospace/miso-gallery/issues/668)) ([#672](https://github.com/misospace/miso-gallery/issues/672)) ([533ba4c](https://github.com/misospace/miso-gallery/commit/533ba4cc82d4c55b9cef0674a3d26d5f547a80bb))
* **metadata:** cap miso:category and miso:rolls entry lengths (issue [#650](https://github.com/misospace/miso-gallery/issues/650)) ([#658](https://github.com/misospace/miso-gallery/issues/658)) ([425e26f](https://github.com/misospace/miso-gallery/commit/425e26fce90b4533345b37adaa9ca35c2836f1fc))
* **pwa:** precache vendored shared assets and bump cache version (issue [#802](https://github.com/misospace/miso-gallery/issues/802)) ([#809](https://github.com/misospace/miso-gallery/issues/809)) ([e91af0e](https://github.com/misospace/miso-gallery/commit/e91af0ead8450d846896a591831fa6917ed8045f))
* **recent:** render video previews instead of broken image tags ([#758](https://github.com/misospace/miso-gallery/issues/758)) ([ba6bbbc](https://github.com/misospace/miso-gallery/commit/ba6bbbcbaec1e551633260bf34deec3549592eed))
* **release:** preserve latest when rebuilding a historical release (issue [#771](https://github.com/misospace/miso-gallery/issues/771)) ([#776](https://github.com/misospace/miso-gallery/issues/776)) ([6dc0dfd](https://github.com/misospace/miso-gallery/commit/6dc0dfd135adac3f35fd416de5cff01f12ae04ff))
* **renovate:** age-gate mise pin bumps ([#754](https://github.com/misospace/miso-gallery/issues/754)) ([486a6f6](https://github.com/misospace/miso-gallery/commit/486a6f69c42d11088b7afcf5538d58dd80639c46))
* **scan:** prune excluded trees before descending in iter_gallery_items (issue [#687](https://github.com/misospace/miso-gallery/issues/687)) ([#692](https://github.com/misospace/miso-gallery/issues/692)) ([2e24d1d](https://github.com/misospace/miso-gallery/commit/2e24d1d0a97249620f4dafa2b2f8c0757d270c43))
* **security:** backslash-normalize before normpath; guard /tag writes like /api/llm/tags (issue [#649](https://github.com/misospace/miso-gallery/issues/649)) ([#655](https://github.com/misospace/miso-gallery/issues/655)) ([f604c81](https://github.com/misospace/miso-gallery/commit/f604c81275300055a9db4ecee949c0212da5fb4a))
* **security:** cap tag length and tags-per-request in /tag and /api/llm/tags (issue [#669](https://github.com/misospace/miso-gallery/issues/669)) ([#674](https://github.com/misospace/miso-gallery/issues/674)) ([9d2cc4b](https://github.com/misospace/miso-gallery/commit/9d2cc4ba2314a06576704d00031ef3258e76b4c0))
* **security:** refuse startup on malformed OIDC_REQUIRED_CLAIMS instead of disabling claim checks (issue [#680](https://github.com/misospace/miso-gallery/issues/680)) ([#681](https://github.com/misospace/miso-gallery/issues/681)) ([3fe07ea](https://github.com/misospace/miso-gallery/commit/3fe07eafe2b69b019bac5e699eb6b5a41d8a373d))
* **security:** refuse to move the data folder into its own trash (issue [#664](https://github.com/misospace/miso-gallery/issues/664)) ([#665](https://github.com/misospace/miso-gallery/issues/665)) ([ebddb2d](https://github.com/misospace/miso-gallery/commit/ebddb2d65587e21564bd6cece2eb9ff62992d0b0))
* **security:** reject gallery-root folder entries in /bulk-delete (issue [#662](https://github.com/misospace/miso-gallery/issues/662)) ([#663](https://github.com/misospace/miso-gallery/issues/663)) ([5ea0982](https://github.com/misospace/miso-gallery/commit/5ea098251b2c835d7209c9b96ac87a2a8217981a))
* **security:** reject null-byte paths in sanitize_path; guard /tag rel_path (issue [#654](https://github.com/misospace/miso-gallery/issues/654)) ([#661](https://github.com/misospace/miso-gallery/issues/661)) ([4e55c54](https://github.com/misospace/miso-gallery/commit/4e55c542a6540c63a0b254c6d0c0a335308d1962))
* **test:** opt into in-memory rate limiter so test_bounded_scans passes in isolation (issue [#693](https://github.com/misospace/miso-gallery/issues/693)) ([#694](https://github.com/misospace/miso-gallery/issues/694)) ([6895214](https://github.com/misospace/miso-gallery/commit/6895214d6eeca1e88663f8622e51d9c0ea0c5994))
* **thumbnails:** install cache JPEGs atomically via temp file + os.replace ([#723](https://github.com/misospace/miso-gallery/issues/723)) ([82b6529](https://github.com/misospace/miso-gallery/commit/82b6529deab6e6ce596588d473457636c1cfdfc4))
* **thumbnails:** report checked exactly at the integrity-check limit (issue [#775](https://github.com/misospace/miso-gallery/issues/775)) ([#781](https://github.com/misospace/miso-gallery/issues/781)) ([f8894a4](https://github.com/misospace/miso-gallery/commit/f8894a45c6821cea7685062c4d11b6e2615bff1a))
* **ui:** give login submit button an explicit foreground on its orange gradient ([#807](https://github.com/misospace/miso-gallery/issues/807)) ([#808](https://github.com/misospace/miso-gallery/issues/808)) ([2ed2fdc](https://github.com/misospace/miso-gallery/commit/2ed2fdcc90b5f956330f1d395a1def24337333e1))
* **webhook:** cap captured task stdout/stderr to bound worker memory ([#788](https://github.com/misospace/miso-gallery/issues/788)) ([#790](https://github.com/misospace/miso-gallery/issues/790)) ([18cc57c](https://github.com/misospace/miso-gallery/commit/18cc57cbf88604162a14e87bd405c4bba7a5e8da))
* **webhook:** compare webhook secret as UTF-8 bytes (issue [#656](https://github.com/misospace/miso-gallery/issues/656)) ([#660](https://github.com/misospace/miso-gallery/issues/660)) ([6b67e8e](https://github.com/misospace/miso-gallery/commit/6b67e8e0976ff9b808ed7b7ebfc01ff421322b89))
* **webhook:** kill task subprocess when a reader thread fails to start ([#792](https://github.com/misospace/miso-gallery/issues/792)) ([#795](https://github.com/misospace/miso-gallery/issues/795)) ([b7b24ff](https://github.com/misospace/miso-gallery/commit/b7b24ffbf02b95ab457447861d3ab93bc5806fe6))


### Performance Improvements

* match bulk thumbnail deletions by exact cache identity ([#691](https://github.com/misospace/miso-gallery/issues/691)) ([950929e](https://github.com/misospace/miso-gallery/commit/950929e2f196ab76ac32948b2611af8e3288559b))
* **trash:** reuse recorded meta size in list_trash instead of walking each tree (issue [#671](https://github.com/misospace/miso-gallery/issues/671)) ([#675](https://github.com/misospace/miso-gallery/issues/675)) ([8168a46](https://github.com/misospace/miso-gallery/commit/8168a46ab90c9e227c3fad3215a784e8eacb7acc))


### Chores

* add LiteLLM review session affinity ([#698](https://github.com/misospace/miso-gallery/issues/698)) ([cae86a6](https://github.com/misospace/miso-gallery/commit/cae86a6225cebf1d55da4d7178266b58949eb721))
* **ci:** migrate Kanmon to v4 ([#778](https://github.com/misospace/miso-gallery/issues/778)) ([eaf53cf](https://github.com/misospace/miso-gallery/commit/eaf53cf32b514f2c51ace28fa5ae75f26523b10c))
* **compliance:** verify AGPL notices and revision-tied artifact delivery (issue [#713](https://github.com/misospace/miso-gallery/issues/713)) ([#747](https://github.com/misospace/miso-gallery/issues/747)) ([3f6dfa0](https://github.com/misospace/miso-gallery/commit/3f6dfa0e8ff0dd53a6feba1aca5ea67402a1d70b))
* prepare AGPL-3.0-only adoption ([#712](https://github.com/misospace/miso-gallery/issues/712)) ([563c2ff](https://github.com/misospace/miso-gallery/commit/563c2ffbbc04f7346d36473e360a7d5f964a86ac))


### Documentation

* add SECURITY.md ([#751](https://github.com/misospace/miso-gallery/issues/751)) ([929a7bb](https://github.com/misospace/miso-gallery/commit/929a7bb452297af610784ec3d973ca55f9c43bbe))
* **readme:** document TRUSTED_PROXIES and TRUST_PROXY in the rate-limit env table ([#736](https://github.com/misospace/miso-gallery/issues/736)) ([4078b48](https://github.com/misospace/miso-gallery/commit/4078b485bfd3cf412e724d59501379833313d524))
* require concise source comments ([#710](https://github.com/misospace/miso-gallery/issues/710)) ([18d3b5a](https://github.com/misospace/miso-gallery/commit/18d3b5abf4715622fc6a9f202ccde3dd1c15f988))
* **ui:** document page styling exceptions and shared-asset update procedure ([#803](https://github.com/misospace/miso-gallery/issues/803)) ([#806](https://github.com/misospace/miso-gallery/issues/806)) ([0b8fb15](https://github.com/misospace/miso-gallery/commit/0b8fb15b9698755342fb52f58103ca29f08dbcb8))


### Refactors

* **bulk-delete:** consolidate duplicated folder-selection guard ([#786](https://github.com/misospace/miso-gallery/issues/786)) ([9a1b901](https://github.com/misospace/miso-gallery/commit/9a1b90153a001fa98bc45197e388227d7df0ec5c))
* collapse dead stores and single-use indirection left from module extraction ([#793](https://github.com/misospace/miso-gallery/issues/793)) ([d29989a](https://github.com/misospace/miso-gallery/commit/d29989a3c11e809b272f728fd1f7d7c49ff17ae8))
* **oidc:** consolidate refresh-token/expiry session storage ([#798](https://github.com/misospace/miso-gallery/issues/798)) ([3884667](https://github.com/misospace/miso-gallery/commit/3884667a0749d627ab410f9b759cec92809bf033))

## [0.4.0](https://github.com/misospace/miso-gallery/compare/0.3.0...0.4.0) (2026-11-06)


### Features

* **deps:** update dependency certifi (2026.7.22 → 2026.10.18) ([#560](https://github.com/misospace/miso-gallery/issues/560)) ([9b1401e](https://github.com/misospace/miso-gallery/commit/9b1401efec1b8745be653046b8d66b6389c8b568))
* **deps:** update dependency cryptography (41.0.7 → 50.0.2) ([#625](https://github.com/misospace/miso-gallery/issues/625)) ([1f883e7](https://github.com/misospace/miso-gallery/commit/1f883e7d5ccb3ec461da9d04673ecf4084571c4c))
* **deps:** update dependency pillow (12.3.0 → 13.0.0) ([#550](https://github.com/misospace/miso-gallery/issues/550)) ([52a5141](https://github.com/misospace/miso-gallery/commit/52a5141577c639ce460f00284e25dcb31938dea0))
* **deps:** update dependency pillow (12.3.0 → 13.0.0) ([#551](https://github.com/misospace/miso-gallery/issues/551)) ([bd071d2](https://github.com/misospace/miso-gallery/commit/bd071d25bee0d6dfaf14133e1d30027ce9b22122))
* **deps:** update dependency pip (26.2.2 → 26.3) ([#626](https://github.com/misospace/miso-gallery/issues/626)) ([664e018](https://github.com/misospace/miso-gallery/commit/664e018dfa13947ef8247fc9bdeafa596f3a9d67))
* **deps:** update dependency pycparser (3.11 → 3.12) ([#584](https://github.com/misospace/miso-gallery/issues/584)) ([c343833](https://github.com/misospace/miso-gallery/commit/c34383361dd57cfc2ac9648fccaa3002dbe52bc6))
* **deps:** update dependency pytest (9.1.1 → 9.2.0) ([#602](https://github.com/misospace/miso-gallery/issues/602)) ([ea59923](https://github.com/misospace/miso-gallery/commit/ea59923ad8de05c4aa9eae8c946fa5493eee6abb))
* **deps:** update dependency python (3.14.8 → 3.15.0) ([#559](https://github.com/misospace/miso-gallery/issues/559)) ([5f7e3c7](https://github.com/misospace/miso-gallery/commit/5f7e3c7d323a203d63132bdfff8fde0f83dc4c90))
* **deps:** update dependency setuptools (84.0.0 → 84.1.0) ([#566](https://github.com/misospace/miso-gallery/issues/566)) ([022d17f](https://github.com/misospace/miso-gallery/commit/022d17fa334331090dcdd1cf2b3c7f6b906f791c))
* **deps:** update dependency setuptools (84.1.0 → 84.2.0) ([#567](https://github.com/misospace/miso-gallery/issues/567)) ([5c64c07](https://github.com/misospace/miso-gallery/commit/5c64c0716e76a3ce26153a24c3fd49bd39ebe0be))
* **deps:** update python dependencies ([#586](https://github.com/misospace/miso-gallery/issues/586)) ([c61215b](https://github.com/misospace/miso-gallery/commit/c61215b12cd9f3a700a620157a1d15fb072c0a53))
* **deps:** update python dependencies ([#624](https://github.com/misospace/miso-gallery/issues/624)) ([efec3a2](https://github.com/misospace/miso-gallery/commit/efec3a20cddeffab697475548559d6932c6a0dc7))
* **deps:** update python dependencies ([#627](https://github.com/misospace/miso-gallery/issues/627)) ([7b09140](https://github.com/misospace/miso-gallery/commit/7b09140a85a510c8280a949721912ac2c9de8d3a))
* **review:** adopt repository skills and v3.6.0 ([#561](https://github.com/misospace/miso-gallery/issues/561)) ([1e85d6c](https://github.com/misospace/miso-gallery/commit/1e85d6c8b27d0abd5aefd4d562eda949b5f50712))


### Bug Fixes

* **api:** reject non-object JSON bodies on machine mutation endpoints ([#583](https://github.com/misospace/miso-gallery/issues/583)) ([d14924c](https://github.com/misospace/miso-gallery/commit/d14924c089683d7661488165216db68687f9efc6))
* **csp:** pass the per-request CSP nonce into template contexts (issue [#534](https://github.com/misospace/miso-gallery/issues/534)) ([#548](https://github.com/misospace/miso-gallery/issues/548)) ([59b396f](https://github.com/misospace/miso-gallery/commit/59b396f74910a68efcd5ac98c799b69ddf7c62c9))
* **deps:** update dependency authlib (1.9.1 → 1.9.2) ([#620](https://github.com/misospace/miso-gallery/issues/620)) ([5452817](https://github.com/misospace/miso-gallery/commit/545281780a41a8bf6c869372db054dbf1e9f702a))
* **deps:** update dependency authlib (1.9.3 → 1.9.4) ([#628](https://github.com/misospace/miso-gallery/issues/628)) ([fbe2c47](https://github.com/misospace/miso-gallery/commit/fbe2c47d18f20d147f3b46ce13401052dbeec7fa))
* **deps:** update dependency authlib (1.9.4 → 1.9.5) ([#639](https://github.com/misospace/miso-gallery/issues/639)) ([6a0280c](https://github.com/misospace/miso-gallery/commit/6a0280c17a11fbaf77089b2d370597fe9f32dfd8))
* **deps:** update dependency certifi (2026.10.19 → 2026.10.23) ([#591](https://github.com/misospace/miso-gallery/issues/591)) ([c7b3915](https://github.com/misospace/miso-gallery/commit/c7b3915627d6ba50ae182eea1a24f3ab7ed24030))
* **deps:** update dependency coverage (7.17.1 → 7.17.2) ([#629](https://github.com/misospace/miso-gallery/issues/629)) ([4a5dc67](https://github.com/misospace/miso-gallery/commit/4a5dc670f2d4f6ec3b7f5019f7dfb63432a672a0))
* **deps:** update dependency joserfc (1.7.5 → 1.7.7) ([#563](https://github.com/misospace/miso-gallery/issues/563)) ([09af703](https://github.com/misospace/miso-gallery/commit/09af7030662b649f3fe9f7d06004fdd81ddb44b9))
* **deps:** update dependency python (3.15.0 → 3.15.1) ([#575](https://github.com/misospace/miso-gallery/issues/575)) ([9be1da0](https://github.com/misospace/miso-gallery/commit/9be1da0f9343e2dd30844990f86161d3382e9233))
* **deps:** update dependency python (3.15.0 → 3.15.1) ([#576](https://github.com/misospace/miso-gallery/issues/576)) ([2bbb33d](https://github.com/misospace/miso-gallery/commit/2bbb33d1e6e63e81bb085d762cf808f59dc355cd))
* **deps:** update dependency python (3.15.1 → 3.15.2) ([#600](https://github.com/misospace/miso-gallery/issues/600)) ([fb60a50](https://github.com/misospace/miso-gallery/commit/fb60a50ab4c728a1e90261bc0c3b06ca73129499))
* **deps:** update dependency ruff (0.17.2 → 0.17.3) ([#601](https://github.com/misospace/miso-gallery/issues/601)) ([d942faf](https://github.com/misospace/miso-gallery/commit/d942fafd5c9557e31a53a7ce0be2b16b6a7a1392))
* **deps:** update dependency ruff (0.17.3 → 0.17.4) ([#645](https://github.com/misospace/miso-gallery/issues/645)) ([06fb19a](https://github.com/misospace/miso-gallery/commit/06fb19a773434b2a26fefc76dfc3f28e25536b5b))
* **deps:** update python dependencies ([#568](https://github.com/misospace/miso-gallery/issues/568)) ([dd9755a](https://github.com/misospace/miso-gallery/commit/dd9755a7ba721f399f2d0c7c6058297ae8de6b7b))
* **dev:** follow the constraint lock in the bootstrap task (issue [#571](https://github.com/misospace/miso-gallery/issues/571)) ([#578](https://github.com/misospace/miso-gallery/issues/578)) ([77669b5](https://github.com/misospace/miso-gallery/commit/77669b5f836f73db6c106937727becfc3fc71d4f))
* **health:** report the shipped app version on /health instead of a stale literal (issue [#631](https://github.com/misospace/miso-gallery/issues/631)) ([#643](https://github.com/misospace/miso-gallery/issues/643)) ([5a09cab](https://github.com/misospace/miso-gallery/commit/5a09cab90bf12fc277ed077552f30ef8b4d98f65))
* **llm-api:** reject non-boolean destructive flags before media mutation ([#580](https://github.com/misospace/miso-gallery/issues/580)) ([f381ebd](https://github.com/misospace/miso-gallery/commit/f381ebdde9bb1fde1a9148aa653f23eebc45397b)), closes [#572](https://github.com/misospace/miso-gallery/issues/572)
* **llm-api:** reject non-string task values on task/run with 400 ([#582](https://github.com/misospace/miso-gallery/issues/582)) ([#587](https://github.com/misospace/miso-gallery/issues/587)) ([7795c78](https://github.com/misospace/miso-gallery/commit/7795c78962deb57de558e1d4a686c8dd1b096d90))
* **review:** enable specialist Anthropic effort support ([#585](https://github.com/misospace/miso-gallery/issues/585)) ([c8e7388](https://github.com/misospace/miso-gallery/commit/c8e73883dcc9798bf7cd9a9bf70ed6fe6b9b368c))
* **security:** block public media access to trash and hidden directories (issue [#607](https://github.com/misospace/miso-gallery/issues/607)) ([#610](https://github.com/misospace/miso-gallery/issues/610)) ([f8afcce](https://github.com/misospace/miso-gallery/commit/f8afcce10aabb16f2ec6956389fb7fab097e7e78))
* **security:** block symlink metadata leaks through shared resolved-path guard (issue [#611](https://github.com/misospace/miso-gallery/issues/611)) ([#614](https://github.com/misospace/miso-gallery/issues/614)) ([c9c74c4](https://github.com/misospace/miso-gallery/commit/c9c74c446998e0fb1ac9df33469de036d4612da4))
* **security:** bound and expire idle in-memory rate-limit histories ([#558](https://github.com/misospace/miso-gallery/issues/558)) ([#588](https://github.com/misospace/miso-gallery/issues/588)) ([4a81a3d](https://github.com/misospace/miso-gallery/commit/4a81a3d513cf40abf8b245b62eac76ce2754a257))
* **security:** match task placeholders with a restricted key pattern (issue [#634](https://github.com/misospace/miso-gallery/issues/634)) ([#637](https://github.com/misospace/miso-gallery/issues/637)) ([3dac66e](https://github.com/misospace/miso-gallery/commit/3dac66e0d694f545ff3904dbfa53cee42b489328))
* **security:** refuse in-memory fallback on Redis init failure when WEB_CONCURRENCY&gt;1 (issue [#523](https://github.com/misospace/miso-gallery/issues/523)) ([#605](https://github.com/misospace/miso-gallery/issues/605)) ([5ef3d06](https://github.com/misospace/miso-gallery/commit/5ef3d06468c7afb661b10c64f4bef0a47df7c55e))
* **security:** reject unsatisfiable and zero-byte video ranges with 416 (issue [#632](https://github.com/misospace/miso-gallery/issues/632)) ([#641](https://github.com/misospace/miso-gallery/issues/641)) ([5d1126f](https://github.com/misospace/miso-gallery/commit/5d1126fc13594c58706cc07e8926640c664ccf5f))
* **security:** remove duplicate _to_positive_int definition (issue [#522](https://github.com/misospace/miso-gallery/issues/522)) ([#554](https://github.com/misospace/miso-gallery/issues/554)) ([4d445d4](https://github.com/misospace/miso-gallery/commit/4d445d4a1c4484a536610b1ac287158ebb6b2163))
* **security:** render webhook task params in one pass so values cannot re-expand (issue [#630](https://github.com/misospace/miso-gallery/issues/630)) ([#636](https://github.com/misospace/miso-gallery/issues/636)) ([e82cd97](https://github.com/misospace/miso-gallery/commit/e82cd97b664235d9f678d2e6c425d2d3c00b30eb))
* **thumbnails:** bind cache identity to full path digest (issue [#515](https://github.com/misospace/miso-gallery/issues/515)) ([016e93d](https://github.com/misospace/miso-gallery/commit/016e93dd46396b2271a6c0a15e9220596000631f))
* **thumbnails:** bind cache identity to full path digest (issue [#515](https://github.com/misospace/miso-gallery/issues/515)) ([06b5bd8](https://github.com/misospace/miso-gallery/commit/06b5bd83eed4a846df025cc562117f32944af2f0))
* **thumbnails:** contain Pillow decompression-bomb failures ([#573](https://github.com/misospace/miso-gallery/issues/573)) ([#577](https://github.com/misospace/miso-gallery/issues/577)) ([f1772b1](https://github.com/misospace/miso-gallery/commit/f1772b11a5e348a7c4a65d2df2ee056fb96ff7d7))
* **trash:** age dangling-symlink entries via lstat so retention expires them ([#590](https://github.com/misospace/miso-gallery/issues/590)) ([#594](https://github.com/misospace/miso-gallery/issues/594)) ([f47365c](https://github.com/misospace/miso-gallery/commit/f47365c70a495508f10fc01e91e3c0c46d10216f))
* **trash:** claim trash destinations atomically so concurrent deletes cannot overwrite each other ([#609](https://github.com/misospace/miso-gallery/issues/609)) ([4369e7c](https://github.com/misospace/miso-gallery/commit/4369e7ce62bf1d684201292496a44e3faacbb2ca))
* **trash:** consume trashed directory on successful restore ([3c1483d](https://github.com/misospace/miso-gallery/commit/3c1483d93af6abe4255114868165404a65d7af24))
* **trash:** consume trashed directory on successful restore ([2352265](https://github.com/misospace/miso-gallery/commit/2352265df795bb2900460c8ade173e7108c9524c))
* **trash:** continue trash sweep past raced non-ENOENT delete failures ([#597](https://github.com/misospace/miso-gallery/issues/597)) ([#598](https://github.com/misospace/miso-gallery/issues/598)) ([82f7ff7](https://github.com/misospace/miso-gallery/commit/82f7ff702e31f07e549b7b0e19b3e8f676cdc1e8))
* **trash:** delete expired symlink trash entries instead of counting them purged ([#595](https://github.com/misospace/miso-gallery/issues/595)) ([#596](https://github.com/misospace/miso-gallery/issues/596)) ([bcf4558](https://github.com/misospace/miso-gallery/commit/bcf4558b3965adc25f345eddedaaf04e585624bb))
* **trash:** log unrecoverable trash source after cross-device restore and cover fallback ([ec30c17](https://github.com/misospace/miso-gallery/commit/ec30c170ded707edf2919c5fb524750a58eee13e))
* **trash:** protect active restore stages from concurrent trash maintenance ([#564](https://github.com/misospace/miso-gallery/issues/564)) ([7d3c69c](https://github.com/misospace/miso-gallery/commit/7d3c69c47deadeea0476442ab2b4a4997eda5f16))
* **trash:** refuse a restore whose destination parent resolves outside DATA_FOLDER (issue [#615](https://github.com/misospace/miso-gallery/issues/615)) ([#616](https://github.com/misospace/miso-gallery/issues/616)) ([6613457](https://github.com/misospace/miso-gallery/commit/6613457c457797c0a05dddd298f48c0ebe327093))
* **trash:** rename restore payload through the re-verified destination directory (issue [#617](https://github.com/misospace/miso-gallery/issues/617)) ([#618](https://github.com/misospace/miso-gallery/issues/618)) ([6957a8a](https://github.com/misospace/miso-gallery/commit/6957a8a6b898f185cab31bb755a36d2408ee89ac))
* **trash:** reserve restore destinations atomically so concurrent restores keep both payloads (issue [#608](https://github.com/misospace/miso-gallery/issues/608)) ([#612](https://github.com/misospace/miso-gallery/issues/612)) ([658e9b2](https://github.com/misospace/miso-gallery/commit/658e9b26c119eeee2f03c52201a0fc457d1bb1e3))
* **trash:** skip entries that vanish mid-purge sweep ([#565](https://github.com/misospace/miso-gallery/issues/565)) ([#589](https://github.com/misospace/miso-gallery/issues/589)) ([40fe037](https://github.com/misospace/miso-gallery/commit/40fe037108cadb3ad2cad05c3b2c8fc009dcd111))
* **trash:** stage cross-device restore copy to avoid clobbering concurrent winner ([106f680](https://github.com/misospace/miso-gallery/commit/106f680d8d30b3e19226984124e0ee3852dafb08))
* **trash:** stage cross-device restore on dest filesystem, not source ([b0833a1](https://github.com/misospace/miso-gallery/commit/b0833a1736d47de423e9ddfa5ed3c8cb4b969a4d))
* **upload:** accept valid non-faststart MP4/MOV uploads (issue [#494](https://github.com/misospace/miso-gallery/issues/494)) ([#552](https://github.com/misospace/miso-gallery/issues/552)) ([b481bec](https://github.com/misospace/miso-gallery/commit/b481beccf4de469d1c38014a6121babc3ceecbac))
* **upload:** reserve upload destinations with the restore claim so a restore and an upload cannot overwrite each other (issue [#613](https://github.com/misospace/miso-gallery/issues/613)) ([#621](https://github.com/misospace/miso-gallery/issues/621)) ([e35799e](https://github.com/misospace/miso-gallery/commit/e35799eee517de80d055c826029d1e6747fe0b8c))
* **webhook:** reject NUL-bearing task param argv with 400 instead of an uncaught ValueError (issue [#635](https://github.com/misospace/miso-gallery/issues/635)) ([#642](https://github.com/misospace/miso-gallery/issues/642)) ([f08c920](https://github.com/misospace/miso-gallery/commit/f08c920be86fba78f01fa3c10ca99982fd3592f8))


### Performance Improvements

* **tags:** reuse a per-thread SQLite connection instead of reopening per operation (issue [#633](https://github.com/misospace/miso-gallery/issues/633)) ([#640](https://github.com/misospace/miso-gallery/issues/640)) ([8ae69ae](https://github.com/misospace/miso-gallery/commit/8ae69aeba4726ff58fce179acf056d441118161d))


### Chores

* **ci:** disable experimental requirement tracing ([#544](https://github.com/misospace/miso-gallery/issues/544)) ([83fbce9](https://github.com/misospace/miso-gallery/commit/83fbce9763f10d32e599c28dddc11ce7de309436))
* **dev:** add reproducible Python development bootstrap (issue [#553](https://github.com/misospace/miso-gallery/issues/553)) ([#556](https://github.com/misospace/miso-gallery/issues/556)) ([20fa205](https://github.com/misospace/miso-gallery/commit/20fa20529598016742dbf9c7a757f0d4233f4566))
* **packaging:** declare pip install library-only and surface it at import (issue [#547](https://github.com/misospace/miso-gallery/issues/547)) ([#549](https://github.com/misospace/miso-gallery/issues/549)) ([8ce3e99](https://github.com/misospace/miso-gallery/commit/8ce3e99d89312e7cf5d28fe19d776ae267c45592))
* **renovate:** bump pyproject floors in lockstep with requirements pins ([#622](https://github.com/misospace/miso-gallery/issues/622)) ([586c9c8](https://github.com/misospace/miso-gallery/commit/586c9c80d99eb088ee7ae57204f87e40d0eca86e))


### Refactors

* **gallery:** extract gallery scanning and media helpers into gallery_scan.py ([#543](https://github.com/misospace/miso-gallery/issues/543)) ([bb85c6f](https://github.com/misospace/miso-gallery/commit/bb85c6f265cd04930401730078cedaadc41dcd75))
* **health:** consolidate duplicated storage probe sweep ([#593](https://github.com/misospace/miso-gallery/issues/593)) ([c46931f](https://github.com/misospace/miso-gallery/commit/c46931f85cbed2b00e91b44b2e56aa09709d8bdd))
* **llm:** extract /api/llm/* REST API from app.py into llm_api.py (issue [#519](https://github.com/misospace/miso-gallery/issues/519)) ([84aeb17](https://github.com/misospace/miso-gallery/commit/84aeb171f9f920844fa1fea2c3fb433eaf38ed8f))
* **llm:** extract /api/llm/* REST API from app.py into llm_api.py (issue [#519](https://github.com/misospace/miso-gallery/issues/519)) ([4564f96](https://github.com/misospace/miso-gallery/commit/4564f961e53db507f0e5b3d4e77b701991afd19a))
* **oidc:** extract OIDC login/callback/refresh flow from app.py into oidc.py ([d424d4c](https://github.com/misospace/miso-gallery/commit/d424d4cad19af0301dd561360fe53639b2fd61bb))
* **oidc:** extract OIDC login/callback/refresh flow from app.py into oidc.py ([3956339](https://github.com/misospace/miso-gallery/commit/3956339419a729468934cbdac1f4367253e31dbb))
* **webhook:** extract webhook task execution from app.py into webhook_tasks.py (issue [#497](https://github.com/misospace/miso-gallery/issues/497)) ([#603](https://github.com/misospace/miso-gallery/issues/603)) ([c659253](https://github.com/misospace/miso-gallery/commit/c65925313acb1a938bead51667a6448f810cebb8))

## [0.3.0](https://github.com/misospace/miso-gallery/compare/0.2.1...0.3.0) (2026-10-14)


### Features

* **container:** update image python (3.14 → 3.15) ([6aa3afa](https://github.com/misospace/miso-gallery/commit/6aa3afa9c39d82fc9ee51c9d7e4b5f7e3848d23e))
* **container:** update image python (3.14 → 3.15) ([2c28e83](https://github.com/misospace/miso-gallery/commit/2c28e83a7d66b0a3915866c2169854f920f06d71))
* **deps:** update dependency authlib (1.8.0 → 1.9.1) ([4a8d3ea](https://github.com/misospace/miso-gallery/commit/4a8d3ea92f039f88950df00d101cfc268d740c3b))
* **deps:** update dependency authlib (1.8.0 → 1.9.1) ([a6ae9c4](https://github.com/misospace/miso-gallery/commit/a6ae9c4fc8848d401f8eda7b7bc72b5cd603415e))
* **gallery:** show PNG generation metadata in the Details panel ([dbfe90a](https://github.com/misospace/miso-gallery/commit/dbfe90aac864b8f75dfd50ac961f70049de1779e))
* **gallery:** show PNG generation metadata in the Details panel (issue [#510](https://github.com/misospace/miso-gallery/issues/510)) ([9b323f4](https://github.com/misospace/miso-gallery/commit/9b323f4a0bc2a2356126646b761c9242ae24e006))
* **upload:** add authenticated in-browser upload button ([289b258](https://github.com/misospace/miso-gallery/commit/289b258cf190962c7aff48a8fba89706628e3814))
* **upload:** add authenticated in-browser upload button ([9857371](https://github.com/misospace/miso-gallery/commit/98573716e2b300c4b70f8c77f52e523ef7d90953)), closes [#485](https://github.com/misospace/miso-gallery/issues/485)


### Bug Fixes

* **auth:** reject AUTH_TYPE=oidc when OIDC env is incomplete ([b2231f9](https://github.com/misospace/miso-gallery/commit/b2231f9922ad12ac758575cb3809ea87564d2d77))
* **auth:** reject AUTH_TYPE=oidc when OIDC env is incomplete ([c5b5c5b](https://github.com/misospace/miso-gallery/commit/c5b5c5bd1bd38532f02619c949a19669d798ecec)), closes [#449](https://github.com/misospace/miso-gallery/issues/449)
* **ci:** gate build push on fork detection so fork PRs build green (issue [#509](https://github.com/misospace/miso-gallery/issues/509)) ([d4d3216](https://github.com/misospace/miso-gallery/commit/d4d3216c507451b21a4a95a83cb382d8d93eddde))
* **ci:** gate build push on fork detection so fork PRs build green (issue [#509](https://github.com/misospace/miso-gallery/issues/509)) ([e970bfc](https://github.com/misospace/miso-gallery/commit/e970bfc9ae64776e0746b7d6fe541b7a96b9e9f2))
* **deps:** align Authlib minimum with updated runtime pin ([b5e677b](https://github.com/misospace/miso-gallery/commit/b5e677b5ea0ddb6cf674f155489c6bed542e88d6))
* **docker:** package assets/ in the image and add packaging regression test ([33f9e72](https://github.com/misospace/miso-gallery/commit/33f9e721330ebcec9a4f2c316be6222295868fe8))
* **docker:** package assets/ in the image and add packaging regression test ([b13e3e0](https://github.com/misospace/miso-gallery/commit/b13e3e0393384e38d28b6ddfbd1cb7c7fe90bf6b)), closes [#502](https://github.com/misospace/miso-gallery/issues/502)
* **llm:** exclude synthetic root from /api/llm/folders total/has_more ([6289c0b](https://github.com/misospace/miso-gallery/commit/6289c0b4d6c32c86169e957b2b8da4b4e2261d72)), closes [#480](https://github.com/misospace/miso-gallery/issues/480)
* **llm:** guard post-walk stat/relative_to in LLM read endpoints ([4139697](https://github.com/misospace/miso-gallery/commit/4139697f37bce03117f39dfebef6420f050fc286))
* **llm:** guard post-walk stat/relative_to in LLM read endpoints ([237075d](https://github.com/misospace/miso-gallery/commit/237075d223af6065abbd657beb0d4581030d9707)), closes [#480](https://github.com/misospace/miso-gallery/issues/480)
* **security:** fail closed on runtime rate-limiter failure (issue [#508](https://github.com/misospace/miso-gallery/issues/508)) ([82d00ca](https://github.com/misospace/miso-gallery/commit/82d00cabd426ee986409aea92c847b69440c24f4))
* **security:** fail closed on runtime rate-limiter failure (issue [#508](https://github.com/misospace/miso-gallery/issues/508)) ([e8e7951](https://github.com/misospace/miso-gallery/commit/e8e7951c0ed2560bc08c6a791b525812a7fafd07))
* **security:** reject symlinks resolving outside DATA_FOLDER in llm_image() ([5e86b4d](https://github.com/misospace/miso-gallery/commit/5e86b4d959de62773ffc7ddbfa7aa8e4f14e05dd)), closes [#447](https://github.com/misospace/miso-gallery/issues/447)
* **service-worker:** drop nonexistent /assets/style.css and /assets/app.js from CORE_ASSETS ([598c19e](https://github.com/misospace/miso-gallery/commit/598c19e03827314814db52f31d44ac8228a8758a))
* **service-worker:** drop nonexistent /assets/style.css and /assets/app.js from CORE_ASSETS ([54c4c48](https://github.com/misospace/miso-gallery/commit/54c4c48b0860fe5a6ba75aab2de724e28b4a1290)), closes [#479](https://github.com/misospace/miso-gallery/issues/479)
* **upload:** harden destination and content validation ([d36a417](https://github.com/misospace/miso-gallery/commit/d36a417c29ff6f90927681cdaf06ebba58cf1e5a))
* **upload:** reject decompression-bomb warning images instead of 500 ([8e36bbe](https://github.com/misospace/miso-gallery/commit/8e36bbeb2f3181072cafe6ba619d8833630c0663)), closes [#503](https://github.com/misospace/miso-gallery/issues/503)
* **upload:** reject decompression-bomb warning uploads instead of 500 ([50eb53c](https://github.com/misospace/miso-gallery/commit/50eb53cf901c238c18807ceef6470bdc14032ae8))


### Chores

* **ai-review:** upgrade reviewer to v3.2.0 ([c93054f](https://github.com/misospace/miso-gallery/commit/c93054f5d47167f58c8459e774013f334a037cd9))
* **ai-review:** upgrade reviewer to v3.2.0 ([556ff68](https://github.com/misospace/miso-gallery/commit/556ff6842d871a3ac8b81c048f72eb84ca958c65))
* **changelog:** dedupe doubled 0.2.1 release-please entries (issue [#496](https://github.com/misospace/miso-gallery/issues/496)) ([83578f9](https://github.com/misospace/miso-gallery/commit/83578f901560e743fe36490bd7900efc1696bd11))
* **changelog:** dedupe doubled 0.2.1 release-please entries (issue [#496](https://github.com/misospace/miso-gallery/issues/496)) ([4489523](https://github.com/misospace/miso-gallery/commit/4489523b29557d31b7fde2636dfafff1e4141c68))
* update native loop settings ([29656a4](https://github.com/misospace/miso-gallery/commit/29656a4ee1d4a06f8a9c5fa3d2f8230dd1e2a7b5))
* update native loop settings ([c99280f](https://github.com/misospace/miso-gallery/commit/c99280fc6e31ea3f6f4fdfe056b7e25a830cc621))


### Styles

* **test:** add trailing newline to satisfy ruff W292 in python-lint (issue [#509](https://github.com/misospace/miso-gallery/issues/509)) ([6762b1c](https://github.com/misospace/miso-gallery/commit/6762b1c9d6724e0ebc2432d4c93d86f2e5524459))


### Refactors

* **thumbnails:** extract thumbnail and folder-cover logic from app.py (issue [#518](https://github.com/misospace/miso-gallery/issues/518)) ([3fde746](https://github.com/misospace/miso-gallery/commit/3fde746e39c00e2ec472b006bad727f318c41502))
* **thumbnails:** extract thumbnail and folder-cover logic from app.py (issue [#518](https://github.com/misospace/miso-gallery/issues/518)) ([84b1c86](https://github.com/misospace/miso-gallery/commit/84b1c86cb2ff0a292a709c05814b065552b15d20))

## [0.2.1](https://github.com/misospace/miso-gallery/compare/0.2.0...0.2.1) (2026-09-05)


### Bug Fixes

* **auth:** resolve OIDC token refresh URL from discovery metadata ([69d640a](https://github.com/misospace/miso-gallery/commit/69d640a4da879e540c023328817114c9ea7c7dcc)), closes [#450](https://github.com/misospace/miso-gallery/issues/450)
* **recent:** compare scan truncation against the enumeration bound actually used ([b91e9ad](https://github.com/misospace/miso-gallery/commit/b91e9ad50555c1a29ba737f379ed80383d8fd7ce))
* **recent:** truthful truncation banner + single-lstat bounded recent scan ([5e14f50](https://github.com/misospace/miso-gallery/commit/5e14f50e4d4ed0b1b34bdab26365477a1ec7131c))
* **security:** exclude dotfiles and symlinks from index() listing ([5b86765](https://github.com/misospace/miso-gallery/commit/5b86765bcf84030e8b79b19ecec6bf9aac328be1)), closes [#444](https://github.com/misospace/miso-gallery/issues/444)
* **security:** make /auth/oidc/refresh POST-only with CSRF and rate limiting ([b560358](https://github.com/misospace/miso-gallery/commit/b5603581559b4d0ae8076a13b34a9cef9239b6d8)), closes [#454](https://github.com/misospace/miso-gallery/issues/454)
* **security:** rate-limit the OIDC routes to stop provider spam ([7339aff](https://github.com/misospace/miso-gallery/commit/7339aff2e99e63dc873d1c705d490dbb22f771a3)), closes [#446](https://github.com/misospace/miso-gallery/issues/446)
* **security:** reject backslash and dot-prefixed open redirect URLs ([1f5894d](https://github.com/misospace/miso-gallery/commit/1f5894d89ae31e4de7f518ebf68419f19e443d11)), closes [#452](https://github.com/misospace/miso-gallery/issues/452)
* **service-worker:** stop caching authenticated navigation responses and purge caches on auth-state change ([3ff7f05](https://github.com/misospace/miso-gallery/commit/3ff7f0503ea3e45d18cdc0f38d84dd868c4250bc)), closes [#453](https://github.com/misospace/miso-gallery/issues/453)
* **thumbnails:** skip symlinks in integrity check and batch thumbnail removal ([d0ba421](https://github.com/misospace/miso-gallery/commit/d0ba421d4c5b115aea9a429d6d70c6e1dc19e20b)), closes [#445](https://github.com/misospace/miso-gallery/issues/445)
* **trash:** refuse to restore trashed items containing symlinks ([1097e45](https://github.com/misospace/miso-gallery/commit/1097e4527b7c383dd4039bf3e0fa6dbaf382b2b5)), closes [#455](https://github.com/misospace/miso-gallery/issues/455)
* **webhook:** cap concurrent task invocations per worker ([be33796](https://github.com/misospace/miso-gallery/commit/be33796f60ca1ac2b4117c96933b42ce42e5cf2a)), closes [#448](https://github.com/misospace/miso-gallery/issues/448)


### Performance Improvements

* **recent:** single-lstat bounded walk with heap selection and result caching ([f2b6d84](https://github.com/misospace/miso-gallery/commit/f2b6d84eff0474854d3cdad9cc481cd47cb24c46))

## [0.2.0](https://github.com/misospace/miso-gallery/compare/0.1.19...0.2.0) (2026-09-02)


### ⚠ BREAKING CHANGES

* **deps:** Update dependency Pillow (11.3.0 → 12.3.0) ([#369](https://github.com/misospace/miso-gallery/issues/369))
* **deps:** Update dependency pytest (8.4.2 → 9.1.1) ([#370](https://github.com/misospace/miso-gallery/issues/370))

### Features

* **deps:** Update dependency Pillow (11.3.0 → 12.3.0) ([#369](https://github.com/misospace/miso-gallery/issues/369)) ([103dbab](https://github.com/misospace/miso-gallery/commit/103dbab663220d1feb1eb5d82a14317db9f8b3d9))
* **deps:** Update dependency pytest (8.4.2 → 9.1.1) ([#370](https://github.com/misospace/miso-gallery/issues/370)) ([13b84a1](https://github.com/misospace/miso-gallery/commit/13b84a10e2d20ca0d2b4f5384c2a65e18adfb061))
* **deps:** update dependency authlib (1.7.2 → 1.8.0) ([#441](https://github.com/misospace/miso-gallery/issues/441)) ([d403aae](https://github.com/misospace/miso-gallery/commit/d403aae4ff5eb6836bfa40e81149690d9c57157c))
* **deps:** update dependency gunicorn (26.1.0 → 26.2.0) ([#437](https://github.com/misospace/miso-gallery/issues/437)) ([8435dde](https://github.com/misospace/miso-gallery/commit/8435dde9bc8955d096859b3415a7aa18c8d7cf04f))


### Bug Fixes

* 401: Make /api/webhook/run reachable when authentication is enabled ([#411](https://github.com/misospace/miso-gallery/issues/411)) ([c1cc26e](https://github.com/misospace/miso-gallery/commit/c1cc26ed8868ac9a8ba8168c01bbe5316a93b4db)), closes [#401](https://github.com/misospace/miso-gallery/issues/401)
* **auth:** exempt /health* from before_request auth gate ([#428](https://github.com/misospace/miso-gallery/issues/428)) ([69c2682](https://github.com/misospace/miso-gallery/commit/69c26822331a0e6da75117b0b241b18f9d52c7eb)), closes [#422](https://github.com/misospace/miso-gallery/issues/422)
* **auth:** repair oidc token refresh ([#410](https://github.com/misospace/miso-gallery/issues/410)) ([2b2d464](https://github.com/misospace/miso-gallery/commit/2b2d46433cad325dde7f1d765f84e4868fc1ac3c))
* Ensure proper LRU eviction for folder cover cache ([#377](https://github.com/misospace/miso-gallery/issues/377)) ([5fa81ae](https://github.com/misospace/miso-gallery/commit/5fa81aea33524eb1a60c542067f2be0b1179dc26)), closes [#348](https://github.com/misospace/miso-gallery/issues/348)
* **gallery:** bound the scan cache with an LRU max-entries cap ([#433](https://github.com/misospace/miso-gallery/issues/433)) ([f0be1e0](https://github.com/misospace/miso-gallery/commit/f0be1e01c3a8efe08e48986507f34f10bb27d9bc)), closes [#420](https://github.com/misospace/miso-gallery/issues/420)
* **llm-api:** enumerate beyond GALLERY_SCAN_LIMIT in /api/llm images, folders, and recent ([#431](https://github.com/misospace/miso-gallery/issues/431)) ([762f2ad](https://github.com/misospace/miso-gallery/commit/762f2ad6037ee8945f7fab6c485c9058b353a974)), closes [#423](https://github.com/misospace/miso-gallery/issues/423)
* **release:** detect app-authored release PRs ([#397](https://github.com/misospace/miso-gallery/issues/397)) ([f8fdea9](https://github.com/misospace/miso-gallery/commit/f8fdea9b55719865ddfcd775e34dbd47fd4032a9))
* **release:** recover already-bumped unpublished versions ([#395](https://github.com/misospace/miso-gallery/issues/395)) ([88eb684](https://github.com/misospace/miso-gallery/commit/88eb6847cea471334d5b7c68aee4ba974f01c9c4))
* **release:** recover missing image tags ([#398](https://github.com/misospace/miso-gallery/issues/398)) ([e9d6fc9](https://github.com/misospace/miso-gallery/commit/e9d6fc958645072c55ade8fe828e873a6f443536)), closes [#0](https://github.com/misospace/miso-gallery/issues/0)
* **release:** restore image recovery workflow ([#399](https://github.com/misospace/miso-gallery/issues/399)) ([cfcbf27](https://github.com/misospace/miso-gallery/commit/cfcbf2739492d3ba2656455dd43bbe6b51a72e92))
* **security:** refuse to ship the per-worker rate limiter by default ([#429](https://github.com/misospace/miso-gallery/issues/429)) ([63dc133](https://github.com/misospace/miso-gallery/commit/63dc133b2da4bc9cdcbcd1ae92161b7690c5915c)), closes [#419](https://github.com/misospace/miso-gallery/issues/419)
* **security:** restrict /view and /images routes to media files ([#430](https://github.com/misospace/miso-gallery/issues/430)) ([ef4f2fc](https://github.com/misospace/miso-gallery/commit/ef4f2fc5821a881240e814235e6a74d41a9e0d8c)), closes [#418](https://github.com/misospace/miso-gallery/issues/418)
* **security:** sort CSP integration imports ([#434](https://github.com/misospace/miso-gallery/issues/434)) ([c30b807](https://github.com/misospace/miso-gallery/commit/c30b807227d145f82b248755c8938c4751f0e108)), closes [#421](https://github.com/misospace/miso-gallery/issues/421)
* set gunicorn --timeout to 130s to accommodate webhook tasks up to 120s ([#393](https://github.com/misospace/miso-gallery/issues/393)) ([3970224](https://github.com/misospace/miso-gallery/commit/39702242b990ddb43c990540bc00c0c682c32e67)), closes [#385](https://github.com/misospace/miso-gallery/issues/385)
* **recent:** enumerate beyond GALLERY_SCAN_LIMIT on /recent ([#438](https://github.com/misospace/miso-gallery/issues/438)) ([8b22f9b](https://github.com/misospace/miso-gallery/commit/8b22f9bb781a24f2daffce1f4ee7ecab23e42fad)), closes [#436](https://github.com/misospace/miso-gallery/issues/436)
* **security:** reject symlinks resolving outside DATA_FOLDER in media routes ([#456](https://github.com/misospace/miso-gallery/issues/456)) ([719f201](https://github.com/misospace/miso-gallery/commit/719f2010627af6ab6e4240ae296eecc6119c7b89)), closes [#442](https://github.com/misospace/miso-gallery/issues/442)


### Documentation

* issue contract for the autonomous loop (template + AGENTS.md) ([#396](https://github.com/misospace/miso-gallery/issues/396)) ([7b26526](https://github.com/misospace/miso-gallery/commit/7b265264bb6787e5c620d89f894425a7607bced7))
