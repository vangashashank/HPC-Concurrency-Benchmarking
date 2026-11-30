#include "ConcurrentBST.hpp"
#include <cstdint>
#include <mutex>
#include <vector>

ConcurrentBST::~ConcurrentBST() {
    // Rotate left children upward, then delete nodes with no left child.
    // This avoids recursive unique_ptr destruction for a degenerate tree.
    while (root_) {
        if (root_->left) {
            auto left = std::move(root_->left);
            root_->left = std::move(left->right);
            left->right = std::move(root_);
            root_ = std::move(left);
        } else {
            root_ = std::move(root_->right);
        }
    }
}

bool ConcurrentBST::contains(int key) const {
    std::shared_lock lock(mutex_);
    auto* n = root_.get();
    while (n) {
        if (key == n->key) return true;
        n = key < n->key ? n->left.get() : n->right.get();
    }
    return false;
}

bool ConcurrentBST::insert(int key) {
    std::unique_lock lock(mutex_);
    auto* link = &root_;
    while (*link) {
        if (key == (*link)->key) return false;
        link = key < (*link)->key ? &(*link)->left : &(*link)->right;
    }
    *link = std::make_unique<Node>(key);
    ++count_;
    return true;
}

bool ConcurrentBST::remove(int key) {
    std::unique_lock lock(mutex_);
    auto* n = &root_;
    while (*n && (*n)->key != key)
        n = key < (*n)->key ? &(*n)->left : &(*n)->right;
    if (!*n) return false;
    if (!(*n)->left) *n = std::move((*n)->right);
    else if (!(*n)->right) *n = std::move((*n)->left);
    else {
        auto* successor = &(*n)->right;
        while ((*successor)->left) successor = &(*successor)->left;
        (*n)->key = (*successor)->key;
        *successor = std::move((*successor)->right);
    }
    --count_;
    return true;
}

std::size_t ConcurrentBST::size() const { std::shared_lock lock(mutex_); return count_; }

bool ConcurrentBST::validate() const {
    std::shared_lock lock(mutex_);
    std::size_t found = 0;
    struct Entry { const Node* node; long long low, high; };
    std::vector<Entry> stack;
    if (root_) stack.push_back({root_.get(), INT64_MIN, INT64_MAX});
    while (!stack.empty()) {
        auto [n,low,high] = stack.back();
        stack.pop_back();
        if (n->key <= low || n->key >= high) return false;
        ++found;
        if (n->left) stack.push_back({n->left.get(),low,n->key});
        if (n->right) stack.push_back({n->right.get(),n->key,high});
    }
    return found == count_;
}
