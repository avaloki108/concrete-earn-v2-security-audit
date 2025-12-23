methods {
    function getImplementationByVersion(uint64 version) external returns (address);
    function lastVersion() external returns (uint64);
}

/* --------------------------
   Implementation validity
   -------------------------- */
rule ImplNonZero(uint64 v) {
    env e;
    require v > 0 && v <= lastVersion(e);
    assert getImplementationByVersion(e, v) != 0;
}
