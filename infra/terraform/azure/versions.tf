terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.0" }
    random  = { source = "hashicorp/random", version = "~> 3.6" }
  }
  # Class: local state is fine. Production: remote state in an Azure Storage account
  # backend "azurerm" { resource_group_name = "tfstate-rg" storage_account_name = "..." container_name = "tfstate" key = "medishield.tfstate" }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
