// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

/// @notice Fixture. Values are synthetic and deliberately readable.
contract ApprovalBook {
    address public immutable operator;
    uint256 public approvalTotal;
    error NotOperator();
    event ApprovalRecorded(address indexed author, uint256 oldTotal, uint256 newTotal);

    constructor() { operator = msg.sender; }

    function setTotal(uint256 newTotal) external {
        if (msg.sender != operator) revert NotOperator();
        uint256 oldTotal = approvalTotal;
        approvalTotal = newTotal;
        emit ApprovalRecorded(msg.sender, oldTotal, newTotal);
    }
}
