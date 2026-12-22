variable "subscription_id" {
  description = "Azure subscription id (az account show --query id -o tsv)"
  type        = string
}
variable "prefix" {
  description = "Short lowercase name used for every resource"
  type        = string
  default     = "medishield"
}
variable "location" {
  description = "Azure region"
  type        = string
  default     = "centralindia"
}
variable "node_count" {
  type    = number
  default = 2
}
variable "node_size" {
  description = "Free trial accounts have a small vCPU quota; 2 x Standard_B2s = 4 vCPU"
  type        = string
  default     = "Standard_B2s"
}
variable "tags" {
  type    = map(string)
  default = { project = "medishield", owner = "dataquaint-academy", env = "training" }
}
