已完成本地双研究复核。结果如下：

- **IL17A：可确定上调。**  
  - GSE54456 RNA-seq：log2FC **+6.7**，BH-FDR **7.62×10⁻¹³¹**  
  - GSE14905 微阵列：log2FC **+0.9**，BH-FDR **1.17×10⁻⁴**  
  两个独立研究、跨平台均显著上调。

- **IL6：不能确定总体方向。**  
  - GSE54456：log2FC **+2.6**，FDR **2.19×10⁻³⁶**  
  - GSE14905：log2FC **−1.3**，FDR **8.72×10⁻⁴**  
  两项都显著但方向相反，需第三个独立研究或统一重分析。

- **CACNG3：无确定差异表达证据。**  
  - GSE54456：+0.1，调整后 P=NA  
  - GSE14905：0，FDR=0.367  
  不能把零值或 NA 解释为“确定无变化”。

- **GeneX：无法判断。**  
  两个数据集均没有 `gene_symbol=GeneX` 记录，缺少真实 HGNC 符号、Ensembl ID 或探针 ID。

详细报告已保存至：[artifacts/expression_review.md](./artifacts/expression_review.md)。
