# Legal context and intended scope

This page describes the project's intended purpose and relevant legal context. It is general information, not legal advice, and is not a statement that any particular use of the patcher is lawful. Laws and their application vary by country and depend on the facts.

## Purpose

This project provides source code for a narrowly scoped, offline patcher for an operator-supplied iBSS image for independent device research, continued use, repair-related experimentation, and interoperability work. It does not distribute Apple firmware, signing material, or a complete modified firmware image. The operator is responsible for obtaining and using source firmware lawfully and for deciding whether a proposed use is permitted where they are located.

The project is not affiliated with, sponsored by, or endorsed by Apple. It does not claim that modifying firmware is necessary or appropriate for every repair, that it preserves device security or safety, or that it preserves a warranty or other contractual rights.

## Open-source and non-commercial distribution

The patcher source is published under the [GNU General Public License v3.0 or later](../LICENSE). This repository distributes project-authored source code and documentation only: it does not distribute Apple firmware, pre-patched firmware images, signing material, or a paid patching service. The project should remain free of charge and must not require users to provide personal data in exchange for the software, except data processed solely to improve its security, compatibility, or interoperability.

This distribution model may be relevant to the scope of EU product-liability rules. Directive (EU) 2024/2853 excludes free and open-source software developed or supplied outside the course of a commercial activity. It also explains that contributing to such software, or providing it through an open repository, is not by itself making it available on the market, unless that occurs in the course of a commercial activity. The exclusion is fact-specific: charging for the software, using it in a commercial service, or collecting personal data for other purposes can change the analysis. It does not eliminate other legal duties or liability under applicable national law.

- [Directive (EU) 2024/2853 on liability for defective products (EUR-Lex)](https://eur-lex.europa.eu/eli/dir/2024/2853/oj/eng)

## EU repair legislation

Directive (EU) 2024/1799 establishes rules promoting the repair of certain goods. Its manufacturer repair obligations and restrictions on techniques impeding repair apply to goods, and to the extent, covered by repairability requirements in the EU legal acts listed in the Directive's Annex II. The Directive is not a general authorization for third parties to bypass firmware verification, access controls, or intellectual-property protections. Member States were required to apply their transposing measures from 31 July 2026; the relevant national law should be checked.

Official sources:

- [Directive (EU) 2024/1799 on common rules promoting the repair of goods (EUR-Lex)](https://eur-lex.europa.eu/eli/dir/2024/1799/oj/eng)
- [European Commission: Directive on repair of goods](https://commission.europa.eu/law/law-topic/consumer-protection-law/directive-repair-goods_en)

Commission Regulation (EU) 2023/1670 sets ecodesign requirements for specified smartphones, mobile phones, cordless phones, and slate tablets, including requirements concerning repair, parts, repair information, and software updates. Its application depends on the product and its market-placement dates. This project does not assert that the target device or any particular use is covered by that Regulation or by the Right to Repair Directive.

- [Commission Regulation (EU) 2023/1670 (EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2023/1670/oj/eng)

## Software and copyright context

EU software-copyright rules include limited provisions concerning use by a lawful acquirer and decompilation for interoperability under specified conditions. Their application to a particular firmware modification is fact-specific; this project does not claim that those provisions authorize every patch or use.

- [Directive 2009/24/EC on the legal protection of computer programs (EUR-Lex)](https://eur-lex.europa.eu/eli/dir/2009/24/oj/eng)
- [Directive 2001/29/EC on copyright in the information society (EUR-Lex)](https://eur-lex.europa.eu/eli/dir/2001/29/oj/eng)

The latter Directive addresses legal protection for certain effective technological measures. Its application, including the treatment of computer programs and any relevant exceptions, depends on the measure, conduct, and national law. The fact that this repository supplies patcher source rather than Apple firmware does not by itself resolve those questions.

## Practical limits

The patcher changes firmware behavior, including a verifier branch and boot handoff paths. Use only with devices and software you own or are authorized to test. Do not use it to obtain unauthorized access, defeat another person's security, or distribute firmware or other materials without the required rights. Modifications may cause data loss, malfunction, reduced security, or an unusable device. No warranty, repair outcome, or legal permission is promised.

Before charging for the software, collecting personal data other than as described above, distributing modified firmware, offering a service, or relying on a legal exception, obtain advice from counsel familiar with the law of the relevant country and the particular facts.
