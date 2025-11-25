# QMC Risk Engine

A professional-grade **Quasi-Monte Carlo Risk Engine** for portfolio risk analysis, featuring advanced risk metrics, dynamic market data, and institutional-quality visualizations.

![QMC Risk Engine](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-2.0+-green.svg)
![License](https://img.shields.io/badge/license-MIT-blue.svg)

---

## 🎯 Overview

The QMC Risk Engine is a sophisticated web-based application that calculates Value at Risk (VaR), Conditional Value at Risk (CVaR), and advanced risk metrics for investment portfolios using **Quasi-Monte Carlo simulation** with Sobol sequences. Built for quantitative finance professionals, traders, and risk managers.

### Key Features

✅ **Advanced Risk Metrics**
- VaR & CVaR at multiple confidence levels (90%, 95%, 99%)
- Maximum Drawdown analysis
- Calmar Ratio (Return/Max Drawdown)
- Sortino Ratio (downside risk-adjusted returns)
- Omega Ratio (probability-weighted gains vs losses)
- Sharpe Ratio & Expected Returns

✅ **Quasi-Monte Carlo Simulation**
- Sobol sequences for better convergence than standard Monte Carlo
- Cholesky decomposition for proper correlation handling
- Geometric Brownian Motion (GBM) for asset price modeling
- Configurable simulation parameters (horizon, number of simulations)

✅ **Dynamic Market Data**
- Real-time NIFTY 50 constituents fetching
- 24-hour caching for performance
- Fallback mechanism for reliability
- Auto-scrolling market ticker display

✅ **Portfolio Analysis**
   - Sobol, I. M. (1967). "On the distribution of points in a cube and the approximate evaluation of integrals"

2. **Risk Metrics**
   - Artzner, P. et al. (1999). "Coherent Measures of Risk"
   - Rockafellar, R. T. & Uryasev, S. (2000). "Optimization of Conditional Value-at-Risk"

3. **Portfolio Theory**
   - Markowitz, H. (1952). "Portfolio Selection"
   - Sharpe, W. F. (1966). "Mutual Fund Performance"

---

## 👨‍💻 Author

**Aryan Rajendra Dalvi**

- LinkedIn: [Your LinkedIn]
- GitHub: [@AryanRajendraDalvi](https://github.com/AryanRajendraDalvi)
- Email: your.email@example.com

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- **scipy.stats.qmc**: Quasi-Monte Carlo implementation
- **yfinance**: Market data API
- **Chart.js**: Visualization library
- **NSE India**: Market data source

---

## 📞 Support

For issues, questions, or contributions:

1. **GitHub Issues**: [Report a bug](https://github.com/yourusername/qmc-risk-engine/issues)
2. **Discussions**: [Ask a question](https://github.com/yourusername/qmc-risk-engine/discussions)
3. **Pull Requests**: Contributions welcome!

---

**Built with ❤️ for the quantitative finance community**