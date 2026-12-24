"""
surrogate_model.py
------------------
Surrogate model that predicts EA performance from a feature vector,
enabling the meta-learner to screen configurations cheaply before
committing to expensive real evaluations.

Two backends are supported:
  - ``"rf"``  : scikit-learn RandomForestRegressor  (default, robust)
  - ``"gp"``  : scikit-learn GaussianProcessRegressor (more principled
                uncertainty estimates, slower for large datasets)

The scores are standardised for the fit; predictions and uncertainties come
back in score units. The settings are those the Phase 7 plan fixed on
2026-12-24, before any result: Phase 10 must reproduce Phase 7's predictions
with them.
"""

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
from sklearn.preprocessing import FunctionTransformer, QuantileTransformer, StandardScaler


class SurrogateModel:
    """
    Surrogate regression model for EA performance prediction.

    Parameters
    ----------
    model_type : str, default ``"rf"``
        Backend: ``"rf"`` for Random Forest, ``"gp"`` for Gaussian Process.

    Attributes
    ----------
    is_fitted : bool
        True after at least one call to :meth:`fit`.
    """

    def __init__(self, model_type: str = "rf"):
        self.model_type = model_type
        self.is_fitted = False
        self._scaler_y = StandardScaler()

        if model_type == "rf":
            # features as they are: a forest uses only the order of their values
            self._scaler_X = FunctionTransformer()
            self._model = RandomForestRegressor(
                n_estimators=500,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=1,  # on several threads, two fits differ in the last digits
            )
        elif model_type == "gp":
            # each value's rank mapped to a normal shape, so that no extreme
            # value swamps the kernel
            self._scaler_X = QuantileTransformer(output_distribution="normal")
            kernel = (ConstantKernel(1.0) * Matern(length_scale=1.0, nu=2.5)
                      + WhiteKernel(1.0))
            self._model = GaussianProcessRegressor(
                kernel=kernel,
                n_restarts_optimizer=5,
                normalize_y=True,
                random_state=42,
            )
        else:
            raise ValueError(
                f"Unknown model_type '{model_type}'. Choose 'rf' or 'gp'."
            )

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def fit(self, X, y) -> None:
        """
        Fit the surrogate on observed (feature_vector, performance) pairs.

        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
        y : array-like of shape (n_samples,)
        """
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float).reshape(-1, 1)

        if self.model_type == "gp":
            self._scaler_X.set_params(n_quantiles=len(X))  # every value keeps its own rank
        X_s = self._scaler_X.fit_transform(X)
        y_s = self._scaler_y.fit_transform(y).ravel()

        self._model.fit(X_s, y_s)
        self.is_fitted = True

    # ------------------------------------------------------------------
    # Prediction
    # ------------------------------------------------------------------

    def predict(self, X) -> np.ndarray:
        """
        Predict performance for one or more feature vectors.

        Parameters
        ----------
        X : array-like of shape (n_samples, n_features) or (n_features,)

        Returns
        -------
        np.ndarray of shape (n_samples,)
        """
        if not self.is_fitted:
            raise RuntimeError("SurrogateModel has not been fitted yet.")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        X_s = self._scaler_X.transform(X)
        y_s = self._model.predict(X_s)
        return self._scaler_y.inverse_transform(y_s.reshape(-1, 1)).ravel()

    def predict_with_uncertainty(self, X):
        """
        Predict performance with uncertainty estimates.

        For the GP backend the uncertainty is the posterior standard
        deviation, noise included; for the RF backend, the standard deviation
        of the trees' predictions. Both are in score units, like the means.

        Parameters
        ----------
        X : array-like of shape (n_samples, n_features) or (n_features,)

        Returns
        -------
        means : np.ndarray of shape (n_samples,)
        stds  : np.ndarray of shape (n_samples,)
        """
        if not self.is_fitted:
            raise RuntimeError("SurrogateModel has not been fitted yet.")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        X_s = self._scaler_X.transform(X)

        if self.model_type == "gp":
            y_mean_s, y_std_s = self._model.predict(X_s, return_std=True)
        else:
            tree_preds = np.stack(
                [t.predict(X_s) for t in self._model.estimators_], axis=0
            )
            y_mean_s = tree_preds.mean(axis=0)
            y_std_s = tree_preds.std(axis=0)
        y_mean = self._scaler_y.inverse_transform(
            y_mean_s.reshape(-1, 1)
        ).ravel()
        return y_mean, y_std_s * self._scaler_y.scale_[0]
