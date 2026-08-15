// SPDX-License-Identifier: UNLICENSED
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/access/Ownable2Step.sol";

contract Token is ERC20Burnable, ERC20Permit, AccessControl, Ownable2Step {
    bytes32 private constant MINTER_ROLE = keccak256("MINTER_ROLE");

    bytes32 private constant TAXER_ROLE = keccak256("TAXER_ROLE");

    uint256 public constant BPS_100 = 10000;

    // EVENTS

    event BuyRateChanged(uint256 old_, uint256 new_);
    event SellRateChanged(uint256 old_, uint256 new_);
    event TreasuryChanged(address old_, address new_);
    event TaxTreasuryChanged(address old_, address new_);
    event WhitelistAdded(address new_);
    event WhitelistRemoved(address new_);
    event LongGovernanceSet(address account, bool state);
    event ShortGovernanceSet(address account, bool state);

    // ERROR

    error InvalidAddress(address address_);
    error UnauthorizedAccess(address caller);
    error InvalidTaxRate(uint256 taxRate);

    address public minter;
    address public rbs;
    address public treasury;
    address public taxTreasury;

    uint256 public longGovernanceRatio;
    uint256 public shortGovernanceRatio;

    mapping(address => bool) public longGovernanceList;
    mapping(address => bool) public shortGovernanceList;
    mapping(address => bool) public whitelist;

    constructor(
        string memory name,
        string memory symbol,
        uint totalSupply,
        address minter_,
        address rbs_,
        address treasury_,
        address taxTreasury_,
        address mintTo
    ) ERC20(name, symbol) ERC20Permit(name) Ownable(msg.sender) {
        if (minter_ == address(0)) revert InvalidAddress(minter_);
        if (rbs_ == address(0)) revert InvalidAddress(rbs_);
        if (mintTo == address(0)) revert InvalidAddress(mintTo);

        minter = minter_;
        rbs = rbs_;

        treasury = treasury_;
        taxTreasury = taxTreasury_;
        longGovernanceRatio = 9999;
        shortGovernanceRatio = 250;

        _grantRole(MINTER_ROLE, rbs);
        _grantRole(MINTER_ROLE, minter);

        _mint(mintTo, totalSupply);
    }

    function transfer(
        address to,
        uint256 value
    ) public override returns (bool) {
        address owner = _msgSender();

        uint256 tax = _collectGovernance(owner, to, value);

        _transfer(owner, to, value - tax);
        return true;
    }

    function transferFrom(
        address from,
        address to,
        uint256 value
    ) public override returns (bool) {
        address spender = _msgSender();
        _spendAllowance(from, spender, value);

        uint256 tax = _collectGovernance(from, to, value);

        _transfer(from, to, value - tax);
        return true;
    }

    function _collectGovernance(
        address from,
        address to,
        uint256 value
    ) internal returns (uint256) {
        uint256 tax = 0;

        // if treasury address is not set, tax = 0
        if (treasury == address(0)) {
            return tax;
        }

        if (longGovernanceList[from] && !whitelist[from] && !whitelist[to]) {
            // buy tax, `from` address is taxed
            tax = (value * longGovernanceRatio) / BPS_100;
            _transfer(from, treasury, tax);
        }
        // handle LP pool sell event
        else if (
            shortGovernanceList[to] && !whitelist[from] && !whitelist[to]
        ) {
            // sell tax, `to` address is taxed
            tax = (value * shortGovernanceRatio) / BPS_100;
            _transfer(from, treasury, tax);
        }

        return tax;
    }

    // GOVERNANCE FUNCTIONS

    function setBuyRates(uint256 _taxRate) external onlyOwner {
        if (_taxRate > BPS_100) revert InvalidTaxRate(_taxRate);

        uint256 _cur = longGovernanceRatio;
        longGovernanceRatio = _taxRate;
        emit BuyRateChanged(_cur, longGovernanceRatio);
    }

    function setSellRates(uint256 _taxRate) external onlyOwner {
        if (_taxRate > BPS_100) revert InvalidTaxRate(_taxRate);

        uint256 _cur = shortGovernanceRatio;
        shortGovernanceRatio = _taxRate;
        emit SellRateChanged(_cur, shortGovernanceRatio);
    }

    function setTreasuryAddress(address _treasury) external onlyOwner {
        address _cur = treasury;
        treasury = _treasury;
        emit TreasuryChanged(_cur, treasury);
    }

    function setTaxTreasuryAddress(address _taxTreasury) external onlyOwner {
        address _cur = taxTreasury;
        taxTreasury = _taxTreasury;
        emit TaxTreasuryChanged(_cur, taxTreasury);
    }

    function addWhitelist(address _addr) external onlyOwner {
        whitelist[_addr] = true;
        emit WhitelistAdded(_addr);
    }

    function removeWhitelist(address _addr) external onlyOwner {
        whitelist[_addr] = false;
        emit WhitelistRemoved(_addr);
    }

    function setLongGovernanceList(
        address _taxAddress,
        bool state
    ) external onlyOwner {
        longGovernanceList[_taxAddress] = state;
        emit LongGovernanceSet(_taxAddress, longGovernanceList[_taxAddress]);
    }

    function setShortGovernanceList(
        address _taxAddress,
        bool state
    ) external onlyOwner {
        shortGovernanceList[_taxAddress] = state;
        emit ShortGovernanceSet(_taxAddress, shortGovernanceList[_taxAddress]);
    }

    function grantTaxer(address account) external onlyOwner {
        _grantRole(TAXER_ROLE, account);
    }

    function revokeTaxer(address account) external onlyOwner {
        _revokeRole(TAXER_ROLE, account);
    }

    // MINTER FUNCTIONS

    function mint(address to, uint256 amount) external onlyRole(MINTER_ROLE) {
        _mint(to, amount);
    }

    // TAXER FUNCTIONS

    function transferTax(
        uint256 amount
    ) public onlyRole(TAXER_ROLE) returns (uint256) {
        if (taxTreasury == address(0)) return 0;

        address owner = _msgSender();

        uint256 tax = (amount * shortGovernanceRatio) / BPS_100;

        _transfer(owner, taxTreasury, tax);
        return tax;
    }
}
